from django import forms
from .models import Category, MenuItem

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]

class ItemForm(forms.ModelForm):
    class Meta:
        model = MenuItem
        fields = ["name", "category", "description", "price", "food_type", "is_available"]
