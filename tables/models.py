from django.core.validators import MinValueValidator
from django.db import models

class Table(models.Model):
    LOCATIONS = [("indoor", "Indoor"), ("outdoor", "Outdoor"), ("ac", "AC Hall")]
    STATUSES = [("available", "Available"), ("occupied", "Occupied"),
                ("reserved", "Reserved"), ("cleaning", "Needs Cleaning")]
    number = models.PositiveIntegerField("table number", unique=True, validators=[MinValueValidator(1)])
    capacity = models.PositiveIntegerField("seating capacity", validators=[MinValueValidator(1)])
    location = models.CharField(max_length=10, choices=LOCATIONS)
    status = models.CharField(max_length=10, choices=STATUSES, default="available")
    class Meta:
        ordering = ["number"]
    def __str__(self): return f"Table {self.number} ({self.capacity} seats, {self.get_location_display()})"
