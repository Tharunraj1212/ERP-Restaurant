from django.urls import path
from . import views as v

app_name = "menu"
urlpatterns = [
    path("", v.item_list, name="list"),
    path("items/add/", v.item_edit, name="item_add"),
    path("items/<int:pk>/edit/", v.item_edit, name="item_edit"),
    path("items/<int:pk>/delete/", v.item_delete, name="item_delete"),
    path("categories/add/", v.category_edit, name="cat_add"),
    path("categories/<int:pk>/edit/", v.category_edit, name="cat_edit"),
    path("categories/<int:pk>/delete/", v.category_delete, name="cat_delete"),
]
