from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.db.models import F, Sum
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from backoffice.models import Employee
from billing.models import Bill, Payment
from bookings.models import ACTIVE, Booking
from core.access import can_bill, can_stock, can_hr
from core.erp import can_book, is_admin, is_staff_member, roles
from inventory.models import Item
from menu.models import MenuItem
from orders.models import Order
from suppliers.models import Purchase, Supplier
from tables.models import Table

@login_required
def home(request):
    user, today = request.user, timezone.localdate()
    cards, low_items = [], []

    def card(label, value, note, url):
        cards.append({"label": label, "value": value, "note": note, "url": url})

    mine, admin = roles(user), is_admin(user)
    if admin:
        card("Staff accounts", User.objects.filter(is_active=True).count(), "active users", "/admin/")
    if is_staff_member(user):
        card("Menu", MenuItem.objects.filter(is_available=True).count(), "items available", reverse("menu:list"))
        card("Tables", Table.objects.filter(status="occupied").count(), f"occupied of {Table.objects.count()}", reverse("tables:list"))
    if can_book(user):
        card("Bookings today", Booking.objects.filter(date=today, status__in=ACTIVE).count(), "active", reverse("bookings:list"))
        online_count = Booking.objects.filter(source="online", status__in=["pending", "confirmed"], date__gte=today).count()
        card("Online bookings", online_count, "pending and upcoming", reverse("bookings:list"))
    if admin or mine & {"cashier", "waiter", "kitchen"}:
        card("Orders today", Order.objects.filter(created_at__date=today).count(), "all statuses", reverse("orders:list"))
    if admin or "kitchen" in mine:
        card("Kitchen queue", Order.objects.filter(status__in=["pending", "accepted", "preparing"]).count(), "to prepare", reverse("kitchen:board"))
    if can_bill(user):
        total = Payment.objects.filter(created_at__date=today).aggregate(v=Sum("amount"))["v"] or 0
        card("Collected today", f"₹{total:.2f}", "payments received", reverse("billing:list"))
        card("Open bills", Bill.objects.exclude(status="paid").count(), "pending or partial", reverse("billing:list"))
    if can_hr(user):
        card("Salary Management", "Open", "employee payroll", reverse("bo:payroll"))
        card("Employees", Employee.objects.filter(status="active").count(), "active employees", reverse("bo:employees"))
    if can_stock(user):
        low = Item.objects.filter(is_active=True, quantity__lte=F("minimum"))
        low_items = low[:8]
        card("Low stock", low.count(), "items", reverse("inventory:list") + "?show=low")
        due = Purchase.objects.aggregate(v=Sum(F("total_cost") - F("paid")))["v"] or 0
        card("Suppliers", Supplier.objects.filter(is_active=True).count(), f"₹{due:.2f} due", reverse("suppliers:list"))
    chart = []
    if can_bill(user):
        days = [today - timedelta(days=n) for n in range(6, -1, -1)]
        sums = [Payment.objects.filter(created_at__date=d).aggregate(v=Sum("amount"))["v"] or 0 for d in days]
        top = max(sums) or 1
        chart = [(d, s, int(s * 100 / top)) for d, s in zip(days, sums)]
    old = {"ADMIN", "CASHIER", "WAITER", "KITCHEN"}
    template = f"dashboard/{user.role.lower()}.html" if user.role in old else "dashboard/home.html"
    return render(request, template, {"cards": cards, "low_items": low_items, "chart": chart})

@login_required
def access_denied(request):
    return render(request, "dashboard/access_denied.html", status=403)
