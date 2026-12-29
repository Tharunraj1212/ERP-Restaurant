from django import forms
from django.forms import inlineformset_factory
from menu.models import MenuItem
from tables.models import Table
from .models import Order, OrderItem

class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["order_type", "table", "customer_name", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["table"].queryset = Table.objects.filter(status="available")
        self.fields["table"].required = False

    def clean(self):
        cleaned = super().clean()
        kind, table = cleaned.get("order_type"), cleaned.get("table")
        if kind == "dine_in" and not table:
            self.add_error("table", "Choose a table for dine-in.")
        if kind == "takeaway" and table:
            self.add_error("table", "Takeaway orders do not use a table.")
        return cleaned

class OrderItemForm(forms.ModelForm):
    class Meta:
        model = OrderItem
        fields = ["menu_item", "quantity"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["menu_item"].queryset = MenuItem.objects.filter(is_available=True).select_related("category")

OrderItemFormSet = inlineformset_factory(Order, OrderItem, form=OrderItemForm, extra=3, can_delete=True, min_num=1, validate_min=True)
