from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models

class Item(models.Model):
    UNITS = [("kg", "kg"), ("g", "g"), ("l", "litre"), ("ml", "ml"), ("pcs", "pieces")]
    name = models.CharField(max_length=100, unique=True)
    unit = models.CharField(max_length=3, choices=UNITS)
    quantity = models.DecimalField("current stock", max_digits=12, decimal_places=3, default=0, editable=False)
    minimum = models.DecimalField("minimum stock level", max_digits=12, decimal_places=3, default=0,
                                  validators=[MinValueValidator(0)])
    suppliers = models.ManyToManyField("suppliers.Supplier", blank=True, related_name="items")
    is_active = models.BooleanField("active", default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self): return f"{self.name} ({self.unit})"

    @property
    def is_low(self): return self.quantity <= self.minimum

class Ingredient(models.Model):
    """Stock used to prepare ONE portion of a menu item."""
    menu_item = models.ForeignKey("menu.MenuItem", on_delete=models.CASCADE, related_name="ingredients")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="recipes")
    quantity = models.DecimalField("quantity per portion", max_digits=10, decimal_places=3,
                                   validators=[MinValueValidator(Decimal("0.001"))])

    class Meta:
        ordering = ["menu_item__name", "item__name"]
        constraints = [models.UniqueConstraint(fields=["menu_item", "item"], name="unique_recipe_line")]

    def __str__(self): return f"{self.menu_item}: {self.quantity} {self.item}"

class StockTransaction(models.Model):
    KINDS = [("add", "Added"), ("use", "Used / wasted"), ("purchase", "Purchase"), ("order", "Order usage")]
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="history")
    kind = models.CharField(max_length=8, choices=KINDS)
    change = models.DecimalField(max_digits=12, decimal_places=3)
    balance = models.DecimalField("balance after", max_digits=12, decimal_places=3)
    note = models.CharField(max_length=150, blank=True)
    order_item = models.ForeignKey("orders.OrderItem", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    token = models.UUIDField(unique=True, null=True, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(fields=["order_item", "item"], name="unique_order_stock_use")]
