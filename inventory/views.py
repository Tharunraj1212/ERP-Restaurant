from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from core.access import can_stock, paginate
from core.erp import need, edit, delete
from .forms import ItemForm, MovementForm, RecipeForm
from .models import Ingredient, Item
from .services import move_stock

@need(can_stock)
def item_list(request):
    q = request.GET.get("q", "").strip()
    show = request.GET.get("show", "")
    rows = Item.objects.prefetch_related("suppliers").filter(is_active=show != "archived")
    if q:
        rows = rows.filter(name__icontains=q)
    if show == "low":
        rows = rows.filter(quantity__lte=F("minimum"))
    low = Item.objects.filter(is_active=True, quantity__lte=F("minimum")).count()
    return render(request, "inventory/list.html", {"q": q, "show": show, "low": low, **paginate(request, rows)})

@need(can_stock)
def item_edit(request, pk=None): return edit(request, ItemForm, pk, "inventory:list", "Inventory item")

@need(can_stock)
def item_delete(request, pk): return delete(request, Item, pk, "inventory:list")

@need(can_stock)
def item_detail(request, pk):
    item = get_object_or_404(Item, pk=pk)
    form = MovementForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        if form.used():
            messages.info(request, "That entry was already recorded.")
            return redirect("inventory:detail", pk=pk)
        change = data["amount"] if data["kind"] == "add" else -data["amount"]
        try:
            move_stock(pk, change, data["kind"], request.user, note=data["note"], token=data["token"])
        except ValidationError as error:
            form.add_error("amount", error)
        except IntegrityError:
            messages.info(request, "That entry was already recorded.")
            return redirect("inventory:detail", pk=pk)
        else:
            messages.success(request, "Stock updated.")
            return redirect("inventory:detail", pk=pk)
    return render(request, "inventory/detail.html",
                  {"item": item, "form": form, **paginate(request, item.history.select_related("user"))})

@need(can_stock)
def recipe_list(request):
    q = request.GET.get("q", "").strip()
    rows = Ingredient.objects.select_related("menu_item", "item")
    if q:
        rows = rows.filter(menu_item__name__icontains=q)
    return render(request, "inventory/recipes.html", {"q": q, **paginate(request, rows)})

@need(can_stock)
def recipe_edit(request, pk=None): return edit(request, RecipeForm, pk, "inventory:recipes", "Recipe ingredient")

@need(can_stock)
def recipe_delete(request, pk): return delete(request, Ingredient, pk, "inventory:recipes")
