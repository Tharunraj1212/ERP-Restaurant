from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from core.erp import roles
from tables.models import Table
from .forms import OrderForm, OrderItemFormSet
from .models import Order

ORDER_CREATORS = {"admin", "waiter", "cashier"}
ORDER_VIEWERS = {"admin", "waiter", "cashier"}

def allowed(user, names):
    return user.is_superuser or bool(roles(user) & names)

@login_required
def order_list(request):
    if not allowed(request.user, ORDER_VIEWERS):
        raise PermissionDenied
    qs = Order.objects.select_related("table", "created_by").prefetch_related("items__menu_item")
    status = request.GET.get("status")
    if status in dict(Order.STATUSES):
        qs = qs.filter(status=status)
    return render(request, "orders/list.html", {"orders": qs[:150], "statuses": Order.STATUSES, "selected_status": status})

@login_required
def order_create(request):
    if not allowed(request.user, ORDER_CREATORS):
        raise PermissionDenied
    order = Order(created_by=request.user)
    form = OrderForm(request.POST or None, instance=order)
    formset = OrderItemFormSet(request.POST or None, instance=order, prefix="items")
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            saved = form.save(commit=False)
            saved.created_by = request.user
            if saved.order_type == "dine_in":
                # Lock and re-check the table to prevent simultaneous double booking.
                locked_table = Table.objects.select_for_update().filter(pk=saved.table_id).first()
                if not locked_table or locked_table.status != "available":
                    form.add_error("table", "This table is no longer available. Choose another table.")
                else:
                    saved.save()
                    formset.instance = saved
                    formset.save()
                    locked_table.status = "occupied"
                    locked_table.save(update_fields=["status"])
            else:
                saved.save()
                formset.instance = saved
                formset.save()
        if form.errors:
            return render(request, "orders/form.html", {"form": form, "formset": formset})
        messages.success(request, f"Order {saved.order_number} created and sent to kitchen.")
        return redirect("orders:detail", pk=saved.pk)
    return render(request, "orders/form.html", {"form": form, "formset": formset})

@login_required
def order_detail(request, pk):
    if not allowed(request.user, ORDER_VIEWERS):
        raise PermissionDenied
    order = get_object_or_404(Order.objects.select_related("table", "created_by").prefetch_related("items"), pk=pk)
    return render(request, "orders/detail.html", {"order": order})
