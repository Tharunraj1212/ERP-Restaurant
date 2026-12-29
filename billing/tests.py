import uuid
from decimal import Decimal as D
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from billing.models import Bill, Payment
from bookings.models import Booking
from inventory.models import Ingredient, Item, StockTransaction
from menu.models import Category, MenuItem
from orders.models import Order
from suppliers.models import Purchase, Supplier
from tables.models import Table

class ERPFlowTests(TestCase):
    def setUp(self):
        self.users = {r: User.objects.create_user(r.lower(), password="x-Test-12345", role=r) for r in User.Role.values}
        self.table = Table.objects.create(number=1, capacity=4, location="indoor")
        dish = MenuItem.objects.create(name="Dosa", category=Category.objects.create(name="Tiffin"),
                                       description="d", price=D("100"), food_type="veg")
        self.dish = dish
        self.rice = Item.objects.create(name="Rice", unit="kg", quantity=D("1"), minimum=D("0.8"))
        Ingredient.objects.create(menu_item=dish, item=self.rice, quantity=D("0.150"))

    def as_(self, role):
        self.client.force_login(self.users[role])

    def post(self, name, data=None, *args):
        return self.client.post(reverse(name, args=args), data or {}, follow=True)

    def make_order(self):
        self.as_("WAITER")
        r = self.post("orders:add", {"order_type": "dine_in", "table": self.table.pk, "items-TOTAL_FORMS": 1,
            "items-INITIAL_FORMS": 0, "items-MIN_NUM_FORMS": 1, "items-MAX_NUM_FORMS": 1000,
            "items-0-menu_item": self.dish.pk, "items-0-quantity": 2})
        self.assertEqual(r.status_code, 200)
        return Order.objects.get()

    def cook(self, order):
        self.as_("KITCHEN")
        for status in ["accepted", "preparing", "ready", "completed"]:
            self.assertEqual(self.post("kitchen:status", {"status": status}, order.pk).status_code, 200)

    def test_booking_to_payment(self):
        booking = Booking.objects.create(customer_name="A", phone="9876543210", guests=2, table=self.table,
            date=timezone.localdate(), time=timezone.localtime().time(), status="checked_in")
        Table.objects.update(status="occupied")
        order = self.make_order()
        self.cook(order)
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.quantity, D("0.700"))
        self.assertEqual(StockTransaction.objects.count(), 1)
        bill = Bill.objects.get()
        self.assertEqual((bill.subtotal, bill.tax, bill.total), (D("200"), D("10.00"), D("210.00")))
        self.as_("CASHIER")
        self.post("billing:generate", None, order.pk)
        self.assertEqual(Bill.objects.count(), 1)
        self.post("billing:detail", {"action": "discount", "discount": "20"}, bill.pk)
        bill.refresh_from_db()
        self.assertEqual(bill.total, D("189.00"))
        first = {"action": "pay", "amount": "100", "method": "cash", "token": str(uuid.uuid4())}
        self.post("billing:detail", first, bill.pk)
        self.post("billing:detail", first, bill.pk)
        bill.refresh_from_db()
        self.assertEqual((Payment.objects.count(), bill.status, bill.paid), (1, "partial", D("100")))
        for bad in [{"amount": "500", "method": "cash"}, {"amount": "89", "method": "upi"}, {"amount": "-1", "method": "cash"}]:
            self.post("billing:detail", {"action": "pay", "token": str(uuid.uuid4()), **bad}, bill.pk)
        self.assertEqual(Payment.objects.count(), 1)
        self.post("billing:detail", {"action": "pay", "amount": "89", "method": "upi", "reference": "UTR1",
                                     "token": str(uuid.uuid4())}, bill.pk)
        bill.refresh_from_db(); self.table.refresh_from_db(); booking.refresh_from_db()
        self.assertEqual((bill.status, self.table.status, booking.status), ("paid", "cleaning", "completed"))
        for name, pk in [("billing:invoice", bill.pk), ("billing:receipt", Payment.objects.first().pk)]:
            self.assertEqual(self.client.get(reverse(name, args=[pk])).status_code, 200)
        self.post("tables:clean", None, self.table.pk)
        self.table.refresh_from_db()
        self.assertEqual(self.table.status, "available")

    def test_reject_frees_table_without_using_stock(self):
        order = self.make_order()
        self.as_("KITCHEN")
        self.post("kitchen:status", {"status": "rejected"}, order.pk)
        self.table.refresh_from_db()
        self.assertEqual((self.table.status, StockTransaction.objects.count()), ("cleaning", 0))

    def test_stock_and_suppliers(self):
        self.as_("INVENTORY")
        self.post("suppliers:add", {"name": "Farm", "phone": "9876543210", "is_active": "on"})
        s = Supplier.objects.get()
        data = {"supplier": s.pk, "item": self.rice.pk, "quantity": "5", "total_cost": "300", "invoice_no": "A1",
                "date": "2026-12-21", "token": str(uuid.uuid4())}
        self.post("suppliers:purchase_add", data)
        self.post("suppliers:purchase_add", data)
        self.post("suppliers:purchase_add", {**data, "token": str(uuid.uuid4())})
        p = Purchase.objects.get()
        pay = {"amount": "100", "method": "cash", "token": str(uuid.uuid4())}
        self.post("suppliers:purchase", pay, p.pk)
        self.post("suppliers:purchase", pay, p.pk)
        self.post("inventory:detail", {"kind": "use", "amount": "99", "token": str(uuid.uuid4())}, self.rice.pk)
        p.refresh_from_db(); self.rice.refresh_from_db()
        self.assertEqual((p.paid, p.payment_status, self.rice.quantity), (D("100"), "Partially paid", D("6")))
        self.assertIn(s, self.rice.suppliers.all())
        for url in [reverse("suppliers:report") + "?from=2026-13-99", reverse("suppliers:detail", args=[s.pk]),
                    reverse("suppliers:purchase", args=[p.pk]), reverse("inventory:detail", args=[self.rice.pk])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.post("inventory:delete", None, self.rice.pk), "Cannot delete")

    def test_role_matrix(self):
        allowed = {"billing:list": {"ADMIN", "CASHIER"}, "inventory:list": {"ADMIN", "INVENTORY"},
                   "inventory:recipes": {"ADMIN", "INVENTORY"}, "suppliers:list": {"ADMIN", "INVENTORY"},
                   "suppliers:report": {"ADMIN", "INVENTORY"}, "kitchen:board": {"ADMIN", "KITCHEN"},
                   "orders:list": {"ADMIN", "CASHIER", "WAITER", "KITCHEN"}, "menu:item_add": {"ADMIN"},
                   "dashboard:home": set(User.Role.values)}
        for name, roles in allowed.items():
            for role in User.Role.values:
                self.as_(role)
                self.assertEqual(self.client.get(reverse(name)).status_code, 200 if role in roles else 403, (name, role))
        self.client.logout()
        self.assertEqual(self.client.get(reverse("billing:list")).status_code, 302)
