from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from inventory.models import Item
from suppliers.models import Purchase, Supplier
from .models import Attendance, Employee, PurchaseRequest, Salary, Waste
from .views import run_payroll


class BackofficeTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("boss", "b@example.com", "x-Strong-pass-1")
        self.waiter = User.objects.create_user("w", password="x-Strong-pass-1", role="WAITER")
        self.item = Item.objects.create(name="Rice", unit="kg")
        self.supplier = Supplier.objects.create(name="Agro", phone="9999999999")
        self.client.force_login(self.admin)

    def test_purchase_receive_once_then_waste(self):
        p = PurchaseRequest.objects.create(supplier=self.supplier, item=self.item, quantity=10,
                                           unit_cost=50, requested_by=self.admin)
        url = reverse("bo:purchase", args=[p.pk])
        for action in ["approve", "order", "receive", "receive"]:
            self.client.post(url, {"action": action})
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 10)
        self.assertEqual(Purchase.objects.count(), 1)
        self.client.post(reverse("bo:waste_add"), {"item": self.item.pk, "category": "spoiled",
                                                   "quantity": "2", "reason": "damp"})
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 8)
        self.assertEqual(Waste.objects.get().cost, Decimal("100.00"))

    def test_payroll_uses_attendance(self):
        e = Employee.objects.create(name="A", phone="1", department="K", designation="Cook",
                                    joined=date(2026, 1, 1), basic=3000, overtime_rate=100)
        Attendance.objects.create(employee=e, date=date(2026, 11, 2), status="absent")
        Attendance.objects.create(employee=e, date=date(2026, 11, 3), overtime_hours=2)
        run_payroll(date(2026, 11, 1))
        run_payroll(date(2026, 11, 1))
        self.assertEqual(Salary.objects.get().net, Decimal("3100.00"))

    def test_every_page_and_report_renders(self):
        for name in ["purchases", "purchase_add", "waste", "waste_add", "employees", "employee_add",
                     "attendance", "attendance_add", "leaves", "leave_add", "payroll", "reports"]:
            self.assertEqual(self.client.get(reverse(f"bo:{name}")).status_code, 200, name)
        for kind in ["sales", "profit", "bookings", "orders", "payments", "inventory", "purchases",
                     "suppliers", "waste", "employees", "attendance", "payroll"]:
            self.assertEqual(self.client.get(reverse("bo:reports"), {"kind": kind}).status_code, 200, kind)

    def test_waiter_is_blocked(self):
        self.client.force_login(self.waiter)
        for name in ["purchases", "waste", "employees", "payroll", "reports"]:
            self.assertEqual(self.client.get(reverse(f"bo:{name}")).status_code, 403, name)
