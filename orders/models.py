import uuid
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from menu.models import MenuItem
from tables.models import Table


def make_order_number():
    return f"ORD-{timezone.localdate():%y%m%d}-{uuid.uuid4().hex[:6].upper()}"


class Order(models.Model):
    ORDER_TYPES = [("dine_in", "Dine-in"), ("takeaway", "Takeaway")]
    STATUSES = [
        ("pending", "Pending"), ("accepted", "Accepted"),
        ("preparing", "Preparing"), ("ready", "Ready"),
        ("completed", "Completed"), ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]
    order_number = models.CharField(max_length=24, unique=True, default=make_order_number, editable=False)
    order_type = models.CharField(max_length=10, choices=ORDER_TYPES, default="dine_in")
    table = models.ForeignKey(Table, on_delete=models.PROTECT, null=True, blank=True, related_name="orders")
    customer_name = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    source = models.CharField(max_length=10, choices=[("staff", "Staff"), ("online", "Online")], default="staff")
    booking = models.ForeignKey("bookings.Booking", on_delete=models.SET_NULL, null=True, blank=True, related_name="food_orders")
    scheduled_for = models.DateTimeField(null=True, blank=True, help_text="Requested serving time for online pre-orders.")
    prep_minutes = models.PositiveSmallIntegerField(default=30, help_text="Estimated kitchen preparation minutes.")
    status = models.CharField(max_length=12, choices=STATUSES, default="pending")
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="created_orders")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_number

    @property
    def prep_start_at(self):
        if not self.scheduled_for:
            return None
        from datetime import timedelta
        return self.scheduled_for - timedelta(minutes=self.prep_minutes)

    @property
    def total(self):
        return sum((item.line_total for item in self.items.all()), Decimal("0.00"))

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.order_type == "dine_in" and not self.table_id:
            raise ValidationError({"table": "Select a table for dine-in orders."})
        if self.order_type == "takeaway" and self.table_id:
            raise ValidationError({"table": "Takeaway orders should not have a table."})


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT, related_name="order_lines")
    item_name = models.CharField(max_length=100)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0.01)])

    class Meta:
        ordering = ["id"]

    def save(self, *args, **kwargs):
        if self.menu_item_id and not self.item_name:
            self.item_name = self.menu_item.name
        if self.menu_item_id and not self.unit_price:
            self.unit_price = self.menu_item.price
        super().save(*args, **kwargs)

    @property
    def line_total(self):
        return self.quantity * self.unit_price

    def __str__(self):
        return f"{self.item_name} x {self.quantity}"
