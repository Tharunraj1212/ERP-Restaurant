from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

class Bill(models.Model):
    STATUSES = [("pending", "Pending"), ("partial", "Partially paid"), ("paid", "Paid")]
    order = models.OneToOneField("orders.Order", on_delete=models.PROTECT, related_name="bill")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2)
    tax = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=7, choices=STATUSES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self): return self.number

    @property
    def number(self): return f"INV-{self.pk:06d}"

    @property
    def balance(self): return self.total - self.paid

class Payment(models.Model):
    METHODS = [("cash", "Cash"), ("upi", "UPI"), ("card", "Card"), ("other", "Other")]
    bill = models.ForeignKey(Bill, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    method = models.CharField(max_length=5, choices=METHODS)
    reference = models.CharField("transaction reference", max_length=60, blank=True)
    token = models.UUIDField(unique=True, editable=False)
    received_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["method", "reference"],
                       condition=~models.Q(reference=""), name="unique_payment_reference")]

    @property
    def number(self): return f"RCT-{self.pk:06d}"
