from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from core.erp import need, can_book, is_staff_member
from menu.models import MenuItem
from tables.models import Table
from orders.models import Order, OrderItem
from billing.models import Bill, Payment
from .forms import AvailabilityForm, BookingForm, OnlineForm
from .models import Booking, OnlinePayment, free_tables


def lock():
    # A no-op write obtains a SQLite write lock during the booking transaction.
    Table.objects.update(status=F("status"))


def online_system_user():
    User = get_user_model()
    user, _ = User.objects.get_or_create(
        username="online-booking-system",
        defaults={"email": "online-booking-system@example.invalid", "role": "WAITER", "is_active": False},
    )
    changed = []
    if user.has_usable_password():
        user.set_unusable_password()
        changed.append("password")
    if user.is_active:
        user.is_active = False
        changed.append("is_active")
    if changed:
        user.save(update_fields=changed)
    return user


@need(can_book)
def booking_list(request):
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    day = request.GET.get("date", "")
    rows = Booking.objects.select_related("table", "online_payment").prefetch_related("food_orders").order_by("-date", "-time")
    if q:
        rows = rows.filter(Q(reference__icontains=q) | Q(customer_name__icontains=q) | Q(phone__icontains=q))
    if status:
        rows = rows.filter(status=status)
    if parse_date(day):
        rows = rows.filter(date=parse_date(day))
    return render(request, "bookings/list.html", {
        "rows": rows[:200], "statuses": Booking.STATUSES, "q": q, "status": status,
        "day": day, "can_book": can_book(request.user),
    })


@need(can_book)
def booking_edit(request, pk=None):
    with transaction.atomic():
        if request.method == "POST":
            lock()
        obj = get_object_or_404(Booking, pk=pk) if pk else None
        old_status = obj.status if obj else None
        old_table = obj.table if obj else None
        now = timezone.localtime()
        initial = {} if obj else {"date": now.date(), "time": now.strftime("%H:%M")}
        form = BookingForm(request.POST or None, instance=obj, initial=initial)
        if request.method == "POST" and form.is_valid():
            b = form.instance
            moved = old_status != "checked_in" or old_table != b.table
            if b.status == "checked_in" and moved and b.table.status in ["occupied", "cleaning"]:
                form.add_error("table", "This table is not free right now.")
            else:
                form.save()
                if old_status == "checked_in" and (b.status != "checked_in" or old_table != b.table):
                    Table.objects.filter(pk=old_table.pk).update(status="cleaning")
                if b.status == "checked_in":
                    Table.objects.filter(pk=b.table_id).update(status="occupied")
                elif b.status == "confirmed" and b.table_id:
                    Table.objects.filter(pk=b.table_id, status="available").update(status="reserved")
                if old_table and old_table.pk != b.table_id or (old_table and old_status in ["pending", "confirmed"] and b.status in ["cancelled", "completed", "no_show"]):
                    still_reserved = Booking.objects.filter(table=old_table, status__in=["pending", "confirmed", "checked_in"]).exclude(pk=b.pk).exists()
                    if not still_reserved:
                        Table.objects.filter(pk=old_table.pk, status="reserved").update(status="available")
                messages.success(request, f"Booking {b.reference} saved.")
                return redirect("bookings:list")
    return render(request, "bookings/form.html", {"form": form, "booking": obj})


def online(request):
    """Public customer portal. Payment is explicitly simulated until a gateway is configured."""
    form = OnlineForm(request.POST or None)
    menu_items = MenuItem.objects.filter(is_available=True).select_related("category")
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            lock()
            data = form.cleaned_data
            available = free_tables(data["date"], data["time"], data["guests"], duration=90)
            if not available.exists():
                form.add_error(None, "No suitable table is available for that time. Please choose another slot.")
            else:
                selected = []
                subtotal = Decimal("0.00")
                for item in menu_items:
                    raw_qty = request.POST.get(f"qty_{item.pk}", "0")
                    try:
                        qty = int(raw_qty or 0)
                    except (TypeError, ValueError):
                        qty = 0
                    if qty < 0 or qty > 20:
                        form.add_error(None, "Each food quantity must be between 0 and 20.")
                        break
                    if qty:
                        selected.append((item, qty))
                        subtotal += item.price * qty
                if not form.errors:
                    charge = Decimal(str(getattr(settings, "ONLINE_BOOKING_CHARGE", "200.00")))
                    tax_percent = Decimal(str(getattr(settings, "BILL_TAX_PERCENT", "5")))
                    tax = (subtotal * tax_percent / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    food_total = subtotal + tax
                    booking = form.save(commit=False)
                    booking.source = "online"
                    booking.status = "pending"
                    booking.booking_charge = charge
                    booking.payment_status = "pending"
                    booking.table = None
                    booking.save()
                    order = None
                    if selected:
                        order = Order.objects.create(
                            order_type="dine_in", table=None, customer_name=booking.customer_name,
                            notes="Online pre-order. Prepare for the scheduled serving time.",
                            created_by=online_system_user(), source="online", booking=booking,
                            scheduled_for=timezone.make_aware(datetime.combine(booking.date, booking.time)),
                        )
                        for item, qty in selected:
                            OrderItem.objects.create(order=order, menu_item=item, item_name=item.name,
                                                     quantity=qty, unit_price=item.price)
                    amount = charge + food_total
                    OnlinePayment.objects.create(booking=booking, booking_charge=charge,
                                                 food_amount=food_total, amount=amount)
                    request.session["pending_online_booking"] = booking.reference
                    return redirect("bookings:payment", reference=booking.reference)
    return render(request, "bookings/online.html", {
        "form": form, "menu_items": menu_items,
        "booking_charge": getattr(settings, "ONLINE_BOOKING_CHARGE", "200.00"),
        "tax_percent": getattr(settings, "BILL_TAX_PERCENT", "5"),
    })


def payment_page(request, reference):
    booking = get_object_or_404(Booking.objects.prefetch_related("food_orders__items"), reference=reference)
    payment = get_object_or_404(OnlinePayment, booking=booking)
    if payment.status == "succeeded":
        return render(request, "bookings/payment_result.html", {"booking": booking, "payment": payment, "success": True})
    if payment.status == "failed":
        return render(request, "bookings/payment_result.html", {"booking": booking, "payment": payment, "success": False})
    return render(request, "bookings/payment.html", {"booking": booking, "payment": payment, "demo_mode": settings.DEBUG})


@require_POST
def simulate_payment_success(request, reference):
    """DEMO ONLY: never use this endpoint as proof of a real payment in production."""
    if not settings.DEBUG:
        raise Http404
    with transaction.atomic():
        lock()
        booking = get_object_or_404(Booking.objects.select_for_update(), reference=reference)
        payment = get_object_or_404(OnlinePayment.objects.select_for_update(), booking=booking)
        if payment.status == "succeeded":
            return redirect("bookings:payment", reference=reference)
        if booking.status != "pending":
            messages.error(request, "This booking cannot be paid in its current state.")
            return redirect("bookings:payment", reference=reference)
        available = free_tables(booking.date, booking.time, booking.guests, duration=booking.duration)
        table = available.first()
        if not table:
            payment.status = "failed"
            payment.save(update_fields=["status"])
            booking.payment_status = "failed"
            booking.save(update_fields=["payment_status"])
            messages.error(request, "Sorry, the table was taken before payment confirmation. Please contact the restaurant.")
            return redirect("bookings:payment", reference=reference)

        now = timezone.now()
        transaction_ref = f"DEMO-{uuid.uuid4().hex[:14].upper()}"
        booking.table = table
        booking.status = "confirmed"
        booking.payment_status = "paid"
        booking.paid_at = now
        booking.payment_reference = transaction_ref
        booking.save(update_fields=["table", "status", "payment_status", "paid_at", "payment_reference"])
        Table.objects.filter(pk=table.pk, status="available").update(status="reserved")
        payment.status = "succeeded"
        payment.provider = "demo-test-mode"
        payment.transaction_reference = transaction_ref
        payment.paid_at = now
        payment.save(update_fields=["status", "provider", "transaction_reference", "paid_at"])

        order = booking.food_orders.first()
        if order:
            order.table = table
            order.save(update_fields=["table", "updated_at"])
            subtotal = order.total
            tax_percent = Decimal(str(getattr(settings, "BILL_TAX_PERCENT", "5")))
            tax = (subtotal * tax_percent / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            food_total = subtotal + tax
            bill = Bill.objects.create(order=order, subtotal=subtotal, discount=Decimal("0.00"),
                                       tax_percent=tax_percent, tax=tax, total=food_total,
                                       paid=food_total, status="paid")
            Payment.objects.create(bill=bill, amount=food_total, method="upi", reference=transaction_ref,
                                   token=uuid.uuid4(), received_by=online_system_user())
        messages.success(request, "DEMO payment marked successful. This is not a real money transaction.")
    return redirect("bookings:payment", reference=reference)


@need(can_book)
def availability(request):
    form = AvailabilityForm(request.GET)
    if not form.is_valid():
        return JsonResponse({"tables": []}, status=400)
    return JsonResponse({"tables": [{"id": t.pk, "label": str(t)} for t in free_tables(**form.cleaned_data)]})
