from django.core.paginator import Paginator
from django.shortcuts import render
from core.erp import need, edit, delete, is_admin, roles
from .forms import CategoryForm, ItemForm
from .models import Category, MenuItem

@need(lambda user: is_admin(user) or bool(roles(user) & {"waiter", "cashier"}))
def item_list(request):
    q = request.GET.get("q", "").strip()
    cat = request.GET.get("category", "")
    food_type = request.GET.get("food_type", "")
    admin_user = is_admin(request.user)
    show_unavailable = admin_user and request.GET.get("show_unavailable") == "1"
    items = MenuItem.objects.select_related("category")
    if not show_unavailable:
        items = items.filter(is_available=True)
    if q:
        items = items.filter(name__icontains=q)
    if cat.isdecimal():
        items = items.filter(category_id=cat)
    if food_type in {"veg", "nonveg"}:
        items = items.filter(food_type=food_type)
    return render(request, "menu/list.html", {
        "page": Paginator(items, 12).get_page(request.GET.get("page")),
        "categories": Category.objects.all(), "q": q, "cat": cat,
        "food_type": food_type, "show_unavailable": show_unavailable,
        "admin": admin_user})

@need(is_admin)
def item_edit(request, pk=None): return edit(request, ItemForm, pk, "menu:list", "Menu item")

@need(is_admin)
def item_delete(request, pk): return delete(request, MenuItem, pk, "menu:list")

@need(is_admin)
def category_edit(request, pk=None): return edit(request, CategoryForm, pk, "menu:list", "Category")

@need(is_admin)
def category_delete(request, pk): return delete(request, Category, pk, "menu:list")
