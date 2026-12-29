from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        CASHIER = "CASHIER", "Cashier"
        WAITER = "WAITER", "Waiter"
        KITCHEN = "KITCHEN", "Kitchen Staff"
        INVENTORY = "INVENTORY", "Inventory Staff"
        HR = "HR", "HR Staff"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.WAITER)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def role_label(self):
        return self.get_role_display()
