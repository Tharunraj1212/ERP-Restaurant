from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.erp import roles
from orders.models import Order
from billing.models import Bill
from billing.services import create_bill, release_table
from inventory.services import consume_for_order

KITCHEN_ROLES = {"admin", "kitchen"}

def can_work(user):
    return user.is_superuser or bool(roles(user) & KITCHEN_ROLES)

@login_required
def kot_board(request):
    if not can_work(request.user):
        raise PermissionDenied
    orders = Order.objects.filter(status__in=["pending", "accepted", "preparing", "ready"]).select_related("table", "booking").prefetch_related("items").order_by("scheduled_for", "created_at")
    return render(request, "kitchen/board.html", {"orders": orders, "now": timezone.now()})

@login_required
@require_POST
@transaction.atomic
def update_status(request, pk):
    if not can_work(request.user):
        raise PermissionDenied
    order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
    next_status = request.POST.get("status")
    transitions = {
        "pending": {"accepted", "rejected"},
        "accepted": {"preparing", "rejected"},
        "preparing": {"ready"},
        "ready": {"completed"},
    }
    if next_status not in transitions.get(order.status, set()):
        messages.error(request, "That order status change is not allowed.")
    elif next_status == "preparing" and order.source == "online" and order.prep_start_at and timezone.now() < order.prep_start_at:
        local_start = timezone.localtime(order.prep_start_at).strftime("%d %b %Y, %I:%M %p")
        messages.warning(request, f"Scheduled order: start preparation at {local_start}.")
    elif next_status == "rejected" and Bill.objects.filter(order=order).exists():
        messages.error(request, "This order already has a bill.")
    else:
        order.status = next_status
        order.save(update_fields=["status", "updated_at"])
        if next_status in ("preparing", "ready", "completed"):
            for item in consume_for_order(order, request.user):
                messages.warning(request, f"Low stock: {item.name} ({item.quantity} {item.unit} left).")
        if next_status == "completed":
            create_bill(order)
        if next_status == "rejected":
            release_table(order)
        messages.success(request, f"{order.order_number} updated to {order.get_status_display()}.")
    return redirect("kitchen:board")
