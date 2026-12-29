import uuid
from datetime import datetime, timedelta
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from decimal import Decimal
from django.utils import timezone
from tables.models import Table

ACTIVE = ["pending", "confirmed", "checked_in"]

def make_reference():
    return f"BK-{timezone.localdate():%y%m%d}-{uuid.uuid4().hex[:6].upper()}"

def overlapping(date, time, duration, exclude=None):
    """Active bookings whose time window intersects the requested one."""
    start = datetime.combine(date, time)
    end = start + timedelta(minutes=duration)
    day = timedelta(days=1)
    nearby = Booking.objects.filter(status__in=ACTIVE, date__range=(date - day, date + day),
                                    table__isnull=False).exclude(pk=exclude)
    return [b for b in nearby if b.start < end and start < b.end]

def free_tables(date, time, guests, duration=90, exclude=None):
    busy = {b.table_id for b in overlapping(date, time, duration, exclude)}
    return Table.objects.filter(capacity__gte=guests).exclude(status__in=["occupied", "cleaning"]).exclude(pk__in=busy).order_by("capacity", "number")

class Booking(models.Model):
    STATUSES = [("pending", "Pending"), ("confirmed", "Confirmed"), ("checked_in", "Checked In"),
                ("completed", "Completed"), ("cancelled", "Cancelled"), ("no_show", "No Show")]
    reference = models.CharField(max_length=20, unique=True, default=make_reference, editable=False)
    customer_name = models.CharField(max_length=100)
    phone = models.CharField("phone number", max_length=15,
                             validators=[RegexValidator(r"^\+?\d{10,14}$", "Enter 10 to 14 digits, no spaces.")])
    date = models.DateField("booking date")
    time = models.TimeField("booking time")
    duration = models.PositiveIntegerField("duration (minutes)", default=90,
                                           validators=[MinValueValidator(30), MaxValueValidator(360)])
    guests = models.PositiveIntegerField("number of guests", validators=[MinValueValidator(1)])
    table = models.ForeignKey(Table, on_delete=models.PROTECT, null=True, blank=True, related_name="bookings")
    source = models.CharField(max_length=6, choices=[("online", "Online"), ("walkin", "Walk-in")], default="walkin")
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    booking_charge = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("200.00"))
    payment_status = models.CharField(max_length=10, choices=[("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed")], default="pending")
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-time"]

    def __str__(self): return f"{self.reference} - {self.customer_name}"

    @property
    def start(self): return datetime.combine(self.date, self.time)

    @property
    def end(self): return self.start + timedelta(minutes=self.duration)

    def clean(self):
        if not (self.date and self.time and self.duration and self.guests):
            return
        now = timezone.localtime().replace(tzinfo=None)
        if self._state.adding and self.start < now - timedelta(minutes=15):
            raise ValidationError("The booking time is in the past.")
        if self.status in ["confirmed", "checked_in"] and not self.table:
            raise ValidationError("Assign a table before confirming or checking in.")
        if self.table and self.status in ACTIVE:
            if self.guests > self.table.capacity:
                raise ValidationError("This table is too small for the guest count.")
            if any(b.table_id == self.table_id for b in overlapping(self.date, self.time, self.duration, self.pk)):
                raise ValidationError("This table is already booked for an overlapping time.")


class OnlinePayment(models.Model):
    """Payment record for the public booking flow. Live gateway settlement is configured separately."""
    STATUSES = [("pending", "Pending"), ("succeeded", "Succeeded"), ("failed", "Failed")]
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, related_name="online_payment")
    booking_charge = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    food_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUSES, default="pending")
    provider = models.CharField(max_length=30, default="demo")
    transaction_reference = models.CharField(max_length=80, blank=True, null=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.booking.reference} - {self.amount} ({self.status})"
