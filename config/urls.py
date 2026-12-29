from django.contrib import admin
from django.urls import include, path
from dashboard.root_views import site_entry

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("menu/", include("menu.urls")),
    path("tables/", include("tables.urls")),
    path("bookings/", include("bookings.urls")),
    path("orders/", include("orders.urls")),
    path("kitchen/", include("kitchen.urls")),
    path("billing/", include("billing.urls")),
    path("inventory/", include("inventory.urls")),
    path("suppliers/", include("suppliers.urls")),
    path("", include("backoffice.urls")),
    path("", site_entry, name="login"),
]
