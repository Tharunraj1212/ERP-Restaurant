from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator as Min
from django.db import models
from django.utils import timezone

USER = "accounts.User"
QTY = [Min(Decimal("0.001"))]


def money(label=None, **kw):
    kw.setdefault("default", 0)
    return models.DecimalField(label, max_digits=10, decimal_places=2, validators=[Min(0)], **kw)


class PurchaseRequest(models.Model):
    STATUSES = [("requested", "Requested"), ("approved", "Approved"), ("rejected", "Rejected"),
                ("ordered", "Ordered"), ("received", "Received"), ("cancelled", "Cancelled")]
    supplier = models.ForeignKey("suppliers.Supplier", on_delete=models.PROTECT, related_name="+")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(max_digits=10, decimal_places=3, validators=QTY)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, validators=[Min(Decimal("0.01"))])
    note = models.CharField(max_length=150, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="requested")
    requested_by = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="+")
    decided_by = models.ForeignKey(USER, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    purchase = models.OneToOneField("suppliers.Purchase", on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    @property
    def number(self): return f"PO-{self.pk:06d}"

    @property
    def total(self): return (self.quantity * self.unit_cost).quantize(Decimal("0.01"))


class Waste(models.Model):
    CATEGORIES = [("food", "Food waste"), ("expired", "Expired ingredient"), ("spoiled", "Spoiled food")]
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="+")
    category = models.CharField(max_length=7, choices=CATEGORIES)
    quantity = models.DecimalField(max_digits=10, decimal_places=3, validators=QTY)
    reason = models.CharField(max_length=150)
    unit_cost = money("unit cost (blank = last purchase price)", blank=True)
    cost = money(editable=False)
    date = models.DateField(default=timezone.localdate, editable=False)
    recorded_by = models.ForeignKey(USER, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-id"]


class Employee(models.Model):
    STATUSES = [("active", "Active"), ("inactive", "Inactive"), ("left", "Left")]
    user = models.OneToOneField(USER, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name="login account")
    name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=15)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    department = models.CharField(max_length=60)
    designation = models.CharField(max_length=60)
    joined = models.DateField("joining date", default=timezone.localdate)
    status = models.CharField(max_length=8, choices=STATUSES, default="active")
    basic = money("basic salary (monthly)")
    allowances = money()
    deductions = money()
    overtime_rate = money("overtime pay per hour")

    class Meta:
        ordering = ["name"]

    def __str__(self): return f"{self.code} {self.name}"

    @property
    def code(self): return f"EMP{self.pk:04d}" if self.pk else "New"


class Attendance(models.Model):
    STATUSES = [("present", "Present"), ("absent", "Absent"), ("leave", "Leave")]
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="attendance")
    date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=7, choices=STATUSES, default="present")
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    overtime_hours = models.DecimalField(max_digits=4, decimal_places=2, default=0, validators=[Min(0)])

    class Meta:
        ordering = ["-date", "employee__name"]
        constraints = [models.UniqueConstraint(fields=["employee", "date"], name="unique_attendance_day")]


class Leave(models.Model):
    STATUSES = [("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")]
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="leaves")
    start = models.DateField()
    end = models.DateField()
    reason = models.CharField(max_length=150)
    status = models.CharField(max_length=8, choices=STATUSES, default="pending")

    class Meta:
        ordering = ["-start"]

    def clean(self):
        if self.start and self.end and not 0 <= (self.end - self.start).days <= 90:
            raise ValidationError("End date must be within 90 days on or after the start date.")


class Salary(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="salaries")
    month = models.DateField()
    basic = money()
    allowances = money()
    deductions = money()
    overtime_pay = money()
    absent_deduction = money()
    net = money()
    paid_on = models.DateField(null=True, blank=True)
    method = models.CharField(max_length=20, blank=True)
    reference = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-month", "employee__name"]
        constraints = [models.UniqueConstraint(fields=["employee", "month"], name="unique_salary_month")]


class DemoDataRun(models.Model):
    key = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
    records_created = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.key
