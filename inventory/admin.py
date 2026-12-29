from django.contrib import admin
from .models import Ingredient, Item

admin.site.register([Item, Ingredient])
