from django.urls import path
from . import views as v

app_name = "suppliers"
urlpatterns = [
    path("", v.supplier_list, name="list"),
    path("add/", v.supplier_edit, name="add"),
    path("<int:pk>/", v.supplier_detail, name="detail"),
    path("<int:pk>/edit/", v.supplier_edit, name="edit"),
    path("<int:pk>/delete/", v.supplier_delete, name="delete"),
    path("purchases/add/", v.purchase_add, name="purchase_add"),
    path("purchases/<int:pk>/", v.purchase_detail, name="purchase"),
    path("report/", v.report, name="report"),
]
