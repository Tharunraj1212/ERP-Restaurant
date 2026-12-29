from decimal import Decimal
from django import forms
from core.access import TokenForm
from .models import Ingredient, Item, StockTransaction

class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["name", "unit", "minimum", "suppliers", "is_active"]

class RecipeForm(forms.ModelForm):
    class Meta:
        model = Ingredient
        fields = ["menu_item", "item", "quantity"]

class MovementForm(TokenForm):
    kind = forms.ChoiceField(choices=StockTransaction.KINDS[:2])
    amount = forms.DecimalField(min_value=Decimal("0.001"), max_digits=12, decimal_places=3)

    class Meta:
        model = StockTransaction
        fields = ["note"]
