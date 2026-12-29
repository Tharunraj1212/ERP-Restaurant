from decimal import Decimal
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

POSITIVE = [MinValueValidator(Decimal("0.01"))]
METHODS = [("cash", "Cash"), ("upi", "UPI"), ("card", "Card"), ("bank", "Bank transfer"), ("other", "Other")]

class Supplier(models.Model):
    name = models.CharField(max_length=120, unique=True)
    phone = models.CharField("contact number", max_length=15,
                             validators=[RegexValidator(r"^\+?\d{10,14}$", "Enter 10 to 14 digits, no spaces.")])
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    products = models.TextField("supplied products", blank=True)
    is_active = models.BooleanField("active", default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self): return self.name

class Purchase(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchases")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="purchases")
    quantity = models.DecimalField(max_digits=10, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    total_cost = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    paid = models.DecimalField(max_digits=10, decimal_places=2, default=0, editable=False)
    invoice_no = models.CharField("supplier invoice number", max_length=40, blank=True)
    date = models.DateField(default=timezone.localdate)
    token = models.UUIDField(unique=True, editable=False, null=True)
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [models.UniqueConstraint(fields=["supplier", "invoice_no", "item"],
                       condition=~models.Q(invoice_no=""), name="unique_supplier_invoice_item")]

    def __str__(self): return f"{self.supplier} - {self.item} ({self.date})"

    @property
    def balance(self): return self.total_cost - self.paid

    @property
    def payment_status(self):
        return "Paid" if self.balance <= 0 else "Partially paid" if self.paid else "Pending"

class SupplierPayment(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField(max_length=5, choices=METHODS)
    reference = models.CharField(max_length=60, blank=True)
    token = models.UUIDField(unique=True, editable=False)
    paid_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
