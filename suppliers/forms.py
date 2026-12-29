from django import forms
from core.access import TokenForm
from .models import Purchase, Supplier, SupplierPayment

class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "phone", "email", "address", "products", "is_active"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2}), "products": forms.Textarea(attrs={"rows": 2})}

class PurchaseForm(TokenForm):
    class Meta:
        model = Purchase
        fields = ["supplier", "item", "quantity", "total_cost", "invoice_no", "date"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = Supplier.objects.filter(is_active=True)
        self.fields["item"].queryset = self.fields["item"].queryset.filter(is_active=True)

class PaymentForm(TokenForm):
    class Meta:
        model = SupplierPayment
        fields = ["amount", "method", "reference"]
