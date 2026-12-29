from django.core.validators import MinValueValidator
from django.db import models

class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)
    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"
    def __str__(self): return self.name

class MenuItem(models.Model):
    name = models.CharField("item name", max_length=100)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="items")
    description = models.TextField()
    price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(0.01)])
    food_type = models.CharField("veg / non-veg", max_length=6, choices=[("veg", "Veg"), ("nonveg", "Non-Veg")])
    is_available = models.BooleanField("available", default=True)
    class Meta:
        ordering = ["category__name", "name"]
        constraints = [models.UniqueConstraint(fields=["name", "category"], name="unique_item_per_category")]
    def __str__(self): return self.name
