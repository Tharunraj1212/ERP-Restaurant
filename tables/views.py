from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from core.erp import can_book
from core.erp import need, edit, delete, is_admin
from .forms import TableForm
from .models import Table
from orders.models import Order
from bookings.models import Booking

@need(can_book)
def table_list(request):
    tables = list(Table.objects.all())
    counts = [(key, label, sum(t.status == key for t in tables)) for key, label in Table.STATUSES]
    return render(request, "tables/list.html", {
        "tables": tables, "counts": counts, "admin": is_admin(request.user), "can_clean": can_book(request.user)})

@need(is_admin)
def table_edit(request, pk=None): return edit(request, TableForm, pk, "tables:list", "Table")

@need(is_admin)
def table_delete(request, pk): return delete(request, Table, pk, "tables:list")

@need(can_book)
@require_POST
def table_clean(request, pk):
    # Lock the table while checking linked orders/bookings to avoid a concurrent
    # order being created between the availability check and status update.
    with transaction.atomic():
        table = Table.objects.select_for_update().filter(pk=pk).first()
        if not table or table.status != "cleaning":
            messages.error(request, "This table is not waiting for cleaning.")
            return redirect("tables:list")
        open_orders = (Order.objects.filter(table=table)
                       .exclude(status__in=["rejected", "cancelled"])
                       .exclude(bill__status="paid"))
        active_booking = Booking.objects.filter(table=table, status="checked_in").exists()
        if open_orders.exists() or active_booking:
            messages.error(request, "This table still has an open order or active booking. It cannot be marked available.")
            return redirect("tables:list")
        table.status = "available"
        table.save(update_fields=["status"])
    messages.success(request, "Cleaning completed. Table is available again.")
    return redirect("tables:list")
