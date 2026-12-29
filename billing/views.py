from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.access import can_bill, paginate
from core.erp import need
from orders.models import Order
from .forms import DiscountForm, PaymentForm
from .models import Bill, Payment
from .services import BILLABLE, create_bill, settle, totals

@need(can_bill)
def bill_list(request):
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    rows = Bill.objects.select_related("order__table")
    if status in dict(Bill.STATUSES):
        rows = rows.filter(status=status)
    if q:
        match = Q(order__order_number__icontains=q) | Q(order__customer_name__icontains=q)
        number = q.upper().removeprefix("INV-")
        if number.isdecimal() and len(number) < 10:
            match |= Q(pk=int(number))
        if q.isdecimal() and len(q) < 6:
            match |= Q(order__table__number=int(q))
        rows = rows.filter(match)
    unbilled = Order.objects.filter(status__in=BILLABLE, bill__isnull=True).select_related("table")[:20]
    return render(request, "billing/list.html", {
        "q": q, "status": status, "statuses": Bill.STATUSES, "unbilled": unbilled, **paginate(request, rows)})

@need(can_bill)
@require_POST
def generate(request, order_pk):
    order = get_object_or_404(Order, pk=order_pk)
    try:
        bill = create_bill(order)
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect("orders:detail", pk=order_pk)
    return redirect("billing:detail", pk=bill.pk)

@need(can_bill)
def bill_detail(request, pk):
    action = request.POST.get("action")
    with transaction.atomic():
        qs = Bill.objects.select_for_update() if request.method == "POST" else Bill.objects
        bill = get_object_or_404(qs, pk=pk)
        pay = PaymentForm(request.POST if action == "pay" else None, initial={"amount": bill.balance})
        disc = DiscountForm(request.POST if action == "discount" else None, initial={"discount": bill.discount})
        if action == "discount" and disc.is_valid():
            value = disc.cleaned_data["discount"]
            if bill.paid or bill.status == "paid":
                messages.error(request, "Discount cannot change after payment.")
            elif value > bill.subtotal:
                disc.add_error("discount", "Discount is more than the subtotal.")
            else:
                bill.discount = value
                for name, amount in totals(bill.subtotal, value, bill.tax_percent).items():
                    setattr(bill, name, amount)
                if bill.total == 0:
                    settle(bill)
                else:
                    bill.save()
                messages.success(request, "Discount applied.")
            if not disc.errors:
                return redirect("billing:detail", pk=pk)
        if action == "pay":
            # A resubmitted form is recognised by its token before any other validation.
            token = request.POST.get("token", "")
            if token and token in {str(t) for t in bill.payments.values_list("token", flat=True)}:
                messages.info(request, "That payment was already recorded.")
                return redirect("billing:detail", pk=pk)
            if pay.is_valid():
                if pay.cleaned_data["amount"] > bill.balance:
                    pay.add_error("amount", "Amount is more than the balance due.")
                else:
                    payment = pay.save(commit=False)
                    payment.bill, payment.received_by = bill, request.user
                    payment.token = pay.cleaned_data["token"]
                    try:
                        with transaction.atomic():
                            payment.save()
                    except IntegrityError:
                        messages.error(request, "Duplicate payment: not recorded again.")
                    else:
                        bill.paid += payment.amount
                        settle(bill)
                        messages.success(request, f"Payment of ₹{payment.amount} recorded.")
                    return redirect("billing:detail", pk=pk)
    return render(request, "billing/detail.html", {"bill": bill, "pay": pay, "disc": disc})

@need(can_bill)
def invoice(request, pk):
    bill = get_object_or_404(Bill.objects.select_related("order__table"), pk=pk)
    return render(request, "billing/invoice.html", {"bill": bill})

@need(can_bill)
def receipt(request, pk):
    payment = get_object_or_404(Payment.objects.select_related("bill__order__table", "received_by"), pk=pk)
    return render(request, "billing/receipt.html", {"payment": payment, "bill": payment.bill})
