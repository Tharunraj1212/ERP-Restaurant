from django import forms
from core.access import TokenForm
from .models import Payment

class PaymentForm(TokenForm):
    class Meta:
        model = Payment
        fields = ["amount", "method", "reference"]

    def clean(self):
        data = super().clean()
        data["reference"] = (data.get("reference") or "").strip()
        if data.get("method") in ("upi", "card") and not data["reference"]:
            self.add_error("reference", "Enter the UPI or card transaction reference.")
        return data

class DiscountForm(forms.Form):
    discount = forms.DecimalField(label="Discount (₹)", min_value=0, max_digits=10, decimal_places=2)
