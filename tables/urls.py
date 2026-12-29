from django.urls import path
from . import views as v

app_name = "tables"
urlpatterns = [
    path("", v.table_list, name="list"),
    path("<int:pk>/clean/", v.table_clean, name="clean"),
    path("add/", v.table_edit, name="add"),
    path("<int:pk>/edit/", v.table_edit, name="edit"),
    path("<int:pk>/delete/", v.table_delete, name="delete"),
]
