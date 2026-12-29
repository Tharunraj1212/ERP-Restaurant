from django.urls import path
from . import views as v

app_name = "bookings"
urlpatterns = [
    path("", v.booking_list, name="list"),
    path("add/", v.booking_edit, name="add"),
    path("<int:pk>/edit/", v.booking_edit, name="edit"),
    path("online/", v.online, name="online"),
    path("pay/<str:reference>/", v.payment_page, name="payment"),
    path("pay/<str:reference>/demo-success/", v.simulate_payment_success, name="demo_payment_success"),
    path("availability/", v.availability, name="availability"),
]
