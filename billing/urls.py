from django.urls import path
from . import views as v

app_name = "billing"
urlpatterns = [
    path("", v.bill_list, name="list"),
    path("generate/<int:order_pk>/", v.generate, name="generate"),
    path("<int:pk>/", v.bill_detail, name="detail"),
    path("<int:pk>/invoice/", v.invoice, name="invoice"),
    path("receipt/<int:pk>/", v.receipt, name="receipt"),
]
