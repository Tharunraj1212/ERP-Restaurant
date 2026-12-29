from django.contrib import admin
from .models import Booking, OnlinePayment

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["reference", "customer_name", "date", "time", "guests", "table", "status", "payment_status", "source"]
    list_filter = ["status", "source", "date"]
    search_fields = ["reference", "customer_name", "phone"]

@admin.register(OnlinePayment)
class OnlinePaymentAdmin(admin.ModelAdmin):
    list_display = ["booking", "amount", "status", "provider", "transaction_reference", "created_at"]
    list_filter = ["status", "provider", "created_at"]
    search_fields = ["booking__reference", "booking__customer_name", "transaction_reference"]
    readonly_fields = [field.name for field in OnlinePayment._meta.fields]
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
