from django.core.exceptions import ValidationError
from django.db import transaction
from .models import Ingredient, Item, StockTransaction

@transaction.atomic
def move_stock(item_id, change, kind, user, allow_negative=False, **extra):
    item = Item.objects.select_for_update().get(pk=item_id)
    balance = item.quantity + change
    if balance < 0 and not allow_negative:
        raise ValidationError(f"Only {item.quantity} {item.unit} in stock.")
    item.quantity = balance
    item.save(update_fields=["quantity"])
    StockTransaction.objects.create(item=item, change=change, balance=balance, kind=kind, user=user, **extra)
    return item

@transaction.atomic
def consume_for_order(order, user):
    """Deduct recipe ingredients once per order line. Returns items that are now low.

    Stock may go below zero here: the kitchen must not be blocked by a miscount.
    """
    low = {}
    for line in order.items.all():
        # Ordered by item so two kitchens lock rows in the same order.
        for part in Ingredient.objects.filter(menu_item_id=line.menu_item_id).order_by("item_id"):
            if StockTransaction.objects.filter(order_item=line, item_id=part.item_id).exists():
                continue
            item = move_stock(part.item_id, -part.quantity * line.quantity, "order", user,
                              allow_negative=True, order_item=line, note=order.order_number)
            if item.is_low:
                low[item.pk] = item
    return list(low.values())
