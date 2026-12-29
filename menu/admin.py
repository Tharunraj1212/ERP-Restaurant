from django.contrib import admin
from .models import Category, MenuItem

admin.site.register(Category)

@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "food_type", "is_available"]
    list_filter = ["category", "food_type", "is_available"]
    search_fields = ["name"]
