from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from bookings.models import Booking
from orders.models import Order
from tables.models import Table
from .models import Bill

BILLABLE = ["ready", "completed"]

def totals(subtotal, discount, percent):
    tax = ((subtotal - discount) * percent / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return {"tax": tax, "total": subtotal - discount + tax}

@transaction.atomic
def create_bill(order):
    """Return the order's single bill, creating it if needed."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    existing = Bill.objects.filter(order=order).first()
    if existing:
        return existing
    if order.status not in BILLABLE:
        raise ValidationError("Only ready or completed orders can be billed.")
    subtotal = order.total
    percent = Decimal(settings.BILL_TAX_PERCENT)
    return Bill.objects.create(order=order, subtotal=subtotal, tax_percent=percent, **totals(subtotal, Decimal(0), percent))

def release_table(order):
    """Once nothing is owed at a table, send it to cleaning and close its booking.

    Any non-terminal or unpaid order keeps the table unavailable, regardless of age.
    """
    if not order.table_id:
        return
    # A kitchen ticket marked complete only means the food is served; an online
    # reservation still owns its table until the waiter closes the booking.
    if order.source == "online" and order.booking_id and order.booking.status not in ["completed", "cancelled", "no_show"]:
        return
    still_open = (Order.objects.filter(table_id=order.table_id)
                  .exclude(status__in=["rejected", "cancelled"]).exclude(bill__status="paid"))
    if not still_open.exists():
        Table.objects.filter(pk=order.table_id, status="occupied").update(status="cleaning")
        Booking.objects.filter(table_id=order.table_id, status="checked_in").update(status="completed")

def settle(bill):
    bill.status = "paid" if bill.paid >= bill.total else "partial" if bill.paid else "pending"
    bill.save()
    if bill.status == "paid":
        release_table(bill.order)
