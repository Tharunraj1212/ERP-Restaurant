from datetime import time, timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone
from tables.models import Table
from .models import Booking

class OverlapTests(TestCase):
    def test_double_booking_blocked(self):
        table = Table.objects.create(number=1, capacity=4, location="indoor")
        data = dict(customer_name="A", phone="9876543210", guests=2, table=table,
                    date=timezone.localdate() + timedelta(days=1), status="confirmed")
        Booking.objects.create(time=time(19, 0), **data)
        with self.assertRaises(ValidationError):
            Booking(time=time(20, 0), **data).full_clean()
        Booking(time=time(20, 30), **data).full_clean()

@override_settings(DEBUG=True)
class OnlineBookingFlowTests(TestCase):
    def setUp(self):
        from datetime import time
        from decimal import Decimal
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from menu.models import Category, MenuItem
        self.table = Table.objects.create(number=91, capacity=4, location="indoor")
        category = Category.objects.create(name="Online Test Food")
        self.item = MenuItem.objects.create(name="Test Dosa", category=category, description="Test", price=Decimal("100.00"), food_type="veg")
        self.next_day = timezone.localdate() + timedelta(days=1)
        self.url = reverse("bookings:online")

    def test_table_only_booking_requires_and_records_demo_payment(self):
        from django.urls import reverse
        response = self.client.post(self.url, {"customer_name":"Test Customer", "phone":"9876543210", "date":self.next_day.isoformat(), "time":"19:00", "guests":"2"})
        self.assertEqual(response.status_code, 302)
        booking = Booking.objects.get(customer_name="Test Customer")
        self.assertEqual(booking.status, "pending")
        self.assertEqual(booking.payment_status, "pending")
        self.client.post(reverse("bookings:demo_payment_success", args=[booking.reference]))
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")
        self.assertEqual(booking.payment_status, "paid")
        self.assertIsNotNone(booking.table_id)
        self.assertFalse(booking.food_orders.exists())

    def test_food_preorder_is_paid_and_linked_to_kitchen_order(self):
        from django.urls import reverse
        response = self.client.post(self.url, {"customer_name":"Food Customer", "phone":"9876543211", "date":self.next_day.isoformat(), "time":"20:00", "guests":"2", f"qty_{self.item.pk}":"2"})
        self.assertEqual(response.status_code, 302)
        booking = Booking.objects.get(customer_name="Food Customer")
        order = booking.food_orders.get()
        self.assertEqual(order.source, "online")
        self.assertEqual(order.items.get().quantity, 2)
        self.client.post(reverse("bookings:demo_payment_success", args=[booking.reference]))
        booking.refresh_from_db(); order.refresh_from_db()
        self.assertEqual(booking.payment_status, "paid")
        self.assertEqual(order.status, "pending")
        self.assertIsNotNone(order.scheduled_for)
        self.assertEqual(order.bill.status, "paid")
