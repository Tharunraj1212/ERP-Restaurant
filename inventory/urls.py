from django.urls import path
from . import views as v

app_name = "inventory"
urlpatterns = [
    path("", v.item_list, name="list"),
    path("add/", v.item_edit, name="add"),
    path("<int:pk>/", v.item_detail, name="detail"),
    path("<int:pk>/edit/", v.item_edit, name="edit"),
    path("<int:pk>/delete/", v.item_delete, name="delete"),
    path("recipes/", v.recipe_list, name="recipes"),
    path("recipes/add/", v.recipe_edit, name="recipe_add"),
    path("recipes/<int:pk>/edit/", v.recipe_edit, name="recipe_edit"),
    path("recipes/<int:pk>/delete/", v.recipe_delete, name="recipe_delete"),
]
