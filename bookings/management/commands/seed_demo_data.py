from datetime import date, datetime, time, timedelta
from decimal import Decimal
import random
import uuid

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from backoffice.models import Attendance, DemoDataRun, Employee, Leave, Salary, Waste, PurchaseRequest
from billing.models import Bill, Payment
from bookings.models import Booking, OnlinePayment
from inventory.models import Ingredient, Item, StockTransaction
from inventory.services import move_stock, consume_for_order
from menu.models import Category, MenuItem
from orders.models import Order, OrderItem
from suppliers.models import Purchase, Supplier, SupplierPayment
from tables.models import Table

D = Decimal

class Command(BaseCommand):
    help = "Create linked six-month demo data across all ERP modules without deleting existing records."

    @transaction.atomic
    def handle(self, *args, **options):
        key = "tharun-six-month-demo-v1"
        if DemoDataRun.objects.filter(key=key).exists():
            raise CommandError("Six-month demo data already exists. Existing data was not changed.")
        rng = random.Random(20261223)
        User = get_user_model()
        system_user, _ = User.objects.get_or_create(username="demo-erp-system", defaults={"email": "demo-system@example.invalid", "role": "ADMIN", "is_staff": True})
        system_user.is_active = False
        system_user.set_unusable_password()
        system_user.save(update_fields=["is_active", "password"])

        category_names = ["South Indian", "North Indian", "Starters", "Beverages", "Desserts"]
        categories = {n: Category.objects.get_or_create(name=n)[0] for n in category_names}
        menu_specs = [
            ("Idli", "South Indian", "Steamed rice cakes", D("40"), "veg"),
            ("Masala Dosa", "South Indian", "Crispy dosa with potato masala", D("90"), "veg"),
            ("Veg Meals", "South Indian", "Traditional vegetarian meals", D("130"), "veg"),
            ("Chicken Biryani", "North Indian", "Aromatic chicken biryani", D("190"), "nonveg"),
            ("Paneer Butter Masala", "North Indian", "Paneer in tomato gravy", D("180"), "veg"),
            ("Gobi 65", "Starters", "Crispy cauliflower starter", D("120"), "veg"),
            ("Chicken 65", "Starters", "Spiced chicken starter", D("160"), "nonveg"),
            ("Fresh Lime Soda", "Beverages", "Fresh lime drink", D("55"), "veg"),
            ("Filter Coffee", "Beverages", "South Indian filter coffee", D("35"), "veg"),
            ("Gulab Jamun", "Desserts", "Milk-solid dessert", D("60"), "veg"),
        ]
        menu = [MenuItem.objects.get_or_create(name=n, category=categories[c], defaults={"description": desc, "price": price, "food_type": typ, "is_available": True})[0] for n,c,desc,price,typ in menu_specs]

        table_rows = []
        for number, capacity, loc in [(1,2,"indoor"),(2,2,"indoor"),(3,4,"indoor"),(4,4,"indoor"),(5,4,"ac"),(6,6,"ac"),(7,6,"outdoor"),(8,8,"outdoor")]:
            table_rows.append(Table.objects.get_or_create(number=number, defaults={"capacity":capacity,"location":loc,"status":"available"})[0])

        suppliers = []
        for name, phone, products in [("Demo Fresh Foods","9876501001","Vegetables, fruits"),("Demo Grain Traders","9876501002","Rice, flour"),("Demo Poultry Supply","9876501003","Chicken, eggs"),("Demo Dairy Depot","9876501004","Milk, paneer")]:
            suppliers.append(Supplier.objects.get_or_create(name=name, defaults={"phone":phone,"products":products,"address":"Demo supplier address"})[0])
        inventory_specs = [("Rice","kg",D("250"),D("30")),("Chicken","kg",D("80"),D("15")),("Paneer","kg",D("35"),D("8")),("Potato","kg",D("90"),D("20")),("Onion","kg",D("75"),D("15")),("Cooking Oil","l",D("45"),D("10")),("Milk","l",D("60"),D("12")),("Cauliflower","kg",D("25"),D("5")),("Coffee Powder","kg",D("12"),D("3"))]
        stock = {}
        for n,u,q,m in inventory_specs:
            item = Item.objects.get_or_create(name=n, defaults={"unit":u,"minimum":m,"quantity":D("0")})[0]
            stock[n] = item
            if not item.suppliers.exists(): item.suppliers.add(suppliers[0 if n in ["Potato","Onion","Cauliflower"] else 1 if n=="Rice" else 2 if n=="Chicken" else 3])
            if item.quantity == 0:
                item.quantity = q; item.save(update_fields=["quantity"])
                StockTransaction.objects.get_or_create(item=item, token=uuid.uuid4(), defaults={"kind":"add","change":q,"balance":q,"note":"DEMO6M opening stock","user":system_user})
        recipe_specs = [("Idli","Rice",D("0.08")),("Masala Dosa","Rice",D("0.12")),("Masala Dosa","Potato",D("0.10")),("Veg Meals","Rice",D("0.18")),("Chicken Biryani","Rice",D("0.16")),("Chicken Biryani","Chicken",D("0.18")),("Paneer Butter Masala","Paneer",D("0.12")),("Gobi 65","Cauliflower",D("0.15")),("Chicken 65","Chicken",D("0.12")),("Filter Coffee","Coffee Powder",D("0.012"))]
        for mn, inn, qty in recipe_specs:
            Ingredient.objects.get_or_create(menu_item=next(x for x in menu if x.name==mn), item=stock[inn], defaults={"quantity":qty})

        staff_specs = [("Demo Waiter", "WAITER", "Service", "Waiter"),("Demo Cashier", "CASHIER", "Accounts", "Cashier"),("Demo Kitchen", "KITCHEN", "Kitchen", "Chef"),("Demo Inventory", "INVENTORY", "Stores", "Inventory Assistant"),("Demo HR", "HR", "HR", "HR Assistant")]
        employees=[]
        for i,(name,role,dept,designation) in enumerate(staff_specs, start=1):
            username=f"demo_{role.lower()}"
            u, _=User.objects.get_or_create(username=username, defaults={"email":f"{username}@example.invalid","role":role,"is_active":False})
            if u.has_usable_password(): u.set_unusable_password(); u.save(update_fields=["password"])
            emp, _=Employee.objects.get_or_create(name=name, defaults={"user":u,"phone":f"90000000{i:02d}","email":f"{username}@example.invalid","department":dept,"designation":designation,"joined":timezone.localdate()-timedelta(days=240),"basic":D("18000" if role!="HR" else "22000"),"allowances":D("1500"),"deductions":D("500"),"overtime_rate":D("100")})
            employees.append(emp)

        # Purchases and opening stock movements (six monthly receipts).
        today=timezone.localdate(); start=today-timedelta(days=179)
        for month in range(6):
            day=min(start+timedelta(days=month*30), today)
            for idx, item_name in enumerate(["Rice","Chicken","Potato","Onion"]):
                item=stock[item_name]; qty=D("25" if item_name=="Rice" else "8")
                sup=item.suppliers.first() or suppliers[idx%len(suppliers)]
                purchase, created=Purchase.objects.get_or_create(supplier=sup,item=item,invoice_no=f"DEMO6M-{month+1}-{idx+1}", defaults={"quantity":qty,"total_cost":qty*D("80"),"paid":qty*D("80"),"date":day,"created_by":system_user,"token":uuid.uuid4()})
                if created:
                    item.quantity += qty; item.save(update_fields=["quantity"])
                    StockTransaction.objects.create(item=item,kind="purchase",change=qty,balance=item.quantity,note="DEMO6M purchase",token=uuid.uuid4(),user=system_user)
                    SupplierPayment.objects.create(purchase=purchase, amount=purchase.paid, method="bank",
                        reference=f"DEMO6M-SUP-{month+1}-{idx+1}", token=uuid.uuid4(), paid_by=system_user)

        # Generate one to three realistic bookings and two orders per day over 180 days.
        order_counter=0
        for offset in range(180):
            day=start+timedelta(days=offset)
            online_booking = None
            online_payment_row = None
            for bidx in range(1, rng.randint(2,4)):
                table=table_rows[(offset+bidx)%len(table_rows)]
                guests=min(table.capacity, rng.randint(1,table.capacity))
                hour=rng.choice([12,13,19,20]); minute=rng.choice([0,15,30,45])
                btime=time(hour,minute)
                booking=Booking.objects.create(customer_name=f"Demo Guest {offset:03d}-{bidx}",phone=f"90000{(offset*10+bidx)%100000:05d}",date=day,time=btime,guests=guests,table=table,source=rng.choice(["online","walkin"]),status="completed" if day<today else "confirmed",booking_charge=D("200"),payment_status="paid",paid_at=timezone.now(),payment_reference=f"DEMO6M-BK-{offset}-{bidx}")
                booking_stamp = timezone.make_aware(datetime.combine(day, btime))
                Booking.objects.filter(pk=booking.pk).update(created_at=booking_stamp)
                if booking.source=="online":
                    op = OnlinePayment.objects.create(booking=booking,booking_charge=D("200"),food_amount=D("0"),amount=D("200"),status="succeeded",provider="demo",transaction_reference=f"DEMO6M-PAY-B-{offset}-{bidx}",paid_at=booking_stamp)
                    OnlinePayment.objects.filter(pk=op.pk).update(created_at=booking_stamp)
                    if online_booking is None:
                        online_booking, online_payment_row = booking, op
            for oidx in range(2):
                order_counter+=1
                is_linked_online = bool(online_booking and oidx == 0)
                table = online_booking.table if is_linked_online else table_rows[(offset+oidx+2)%len(table_rows)]
                chosen=rng.sample(menu, k=rng.randint(1,3))
                order=Order.objects.create(order_type="dine_in",table=table,customer_name=(online_booking.customer_name if is_linked_online else f"Demo Customer {offset:03d}-{oidx}"),notes="DEMO6M historical sample",created_by=system_user,status="completed",source=("online" if is_linked_online else "staff"),booking=(online_booking if is_linked_online else None),scheduled_for=(timezone.make_aware(datetime.combine(day, online_booking.time)) if is_linked_online else None))
                subtotal=D("0")
                for item in chosen:
                    qty=rng.randint(1,3)
                    OrderItem.objects.create(order=order,menu_item=item,item_name=item.name,quantity=qty,unit_price=item.price)
                    subtotal += item.price*qty
                tax=(subtotal*D("5")/D("100")).quantize(D("0.01"))
                total=subtotal+tax
                bill=Bill.objects.create(order=order,subtotal=subtotal,discount=D("0"),tax_percent=D("5"),tax=tax,total=total,paid=total,status="paid")
                if is_linked_online:
                    online_payment_row.food_amount = total
                    online_payment_row.amount = online_payment_row.booking_charge + total
                    online_payment_row.save(update_fields=["food_amount", "amount"])
                consume_for_order(order, system_user)
                order_stamp = timezone.make_aware(datetime.combine(day, time(rng.choice([12,13,19,20]), rng.choice([0,15,30,45]))))
                Order.objects.filter(pk=order.pk).update(created_at=order_stamp, updated_at=order_stamp)
                Bill.objects.filter(pk=bill.pk).update(created_at=order_stamp)
                payment_row = Payment.objects.create(bill=bill,amount=total,method=rng.choice(["cash","upi","card"]),reference=f"DEMO6M-RCT-{order_counter}",token=uuid.uuid4(),received_by=system_user)
                Payment.objects.filter(pk=payment_row.pk).update(created_at=order_stamp)

        # A future paid online pre-order remains in the kitchen queue for live workflow testing.
        future_day = today + timedelta(days=1)
        future_table = table_rows[4]
        future_booking = Booking.objects.create(
            customer_name="Demo Online Customer", phone="9000012345", date=future_day, time=time(19, 0),
            guests=3, table=future_table, source="online", status="confirmed", booking_charge=D("200"),
            payment_status="paid", paid_at=timezone.now(), payment_reference="DEMO6M-FUTURE-BOOKING")
        future_item = next(item for item in menu if item.name == "Paneer Butter Masala")
        future_order = Order.objects.create(order_type="dine_in", table=future_table, customer_name=future_booking.customer_name,
            notes="DEMO6M future online pre-order for kitchen schedule testing", created_by=system_user,
            status="pending", source="online", booking=future_booking,
            scheduled_for=timezone.make_aware(datetime.combine(future_day, time(19, 0))), prep_minutes=35)
        OrderItem.objects.create(order=future_order, menu_item=future_item, item_name=future_item.name, quantity=2, unit_price=future_item.price)
        future_bill = Bill.objects.create(order=future_order, subtotal=D("360.00"), discount=D("0.00"),
            tax_percent=D("5.00"), tax=D("18.00"), total=D("378.00"), paid=D("378.00"), status="paid")
        Payment.objects.create(bill=future_bill, amount=D("378.00"), method="upi", reference="DEMO6M-FUTURE-FOOD",
            token=uuid.uuid4(), received_by=system_user)
        OnlinePayment.objects.create(booking=future_booking, booking_charge=D("200"), food_amount=D("378.00"),
            amount=D("578.00"), status="succeeded", provider="demo",
            transaction_reference="DEMO6M-FUTURE-PAYMENT", paid_at=timezone.now())
        Leave.objects.get_or_create(employee=employees[0], start=today + timedelta(days=3), end=today + timedelta(days=4),
            defaults={"reason":"DEMO6M sample personal leave", "status":"pending"})

        # Attendance for each employee for 180 days, with monthly payroll.
        for emp in employees:
            for offset in range(180):
                day=start+timedelta(days=offset)
                if day.weekday()==0: status="leave"
                else: status="absent" if (offset+emp.pk)%23==0 else "present"
                Attendance.objects.get_or_create(employee=emp,date=day,defaults={"status":status,"check_in":time(9,55) if status=="present" else None,"check_out":time(18,5) if status=="present" else None,"overtime_hours":D("1.0") if status=="present" and offset%11==0 else D("0")})
            for month in range(6):
                month_day=(start+timedelta(days=month*30)).replace(day=1)
                basic=emp.basic; net=basic+emp.allowances-emp.deductions
                Salary.objects.get_or_create(employee=emp,month=month_day,defaults={"basic":basic,"allowances":emp.allowances,"deductions":emp.deductions,"overtime_pay":D("500"),"absent_deduction":D("300"),"net":net+D("200"),"paid_on":month_day+timedelta(days=27),"method":"bank","reference":f"DEMO6M-SAL-{emp.pk}-{month}"})
        # Waste and purchase request examples.
        for idx,item_name in enumerate(["Potato","Onion","Cauliflower","Chicken","Milk"]):
            item=stock[item_name]
            waste, created = Waste.objects.get_or_create(item=item,category="food",reason="DEMO6M sample preparation waste",defaults={"quantity":D("0.5"),"unit_cost":D("40"),"cost":D("20"),"date":today-timedelta(days=idx*9),"recorded_by":system_user})
            if created:
                move_stock(item.pk, -D("0.5"), "use", system_user, note="DEMO6M recorded waste")
        PurchaseRequest.objects.get_or_create(supplier=suppliers[0],item=stock["Potato"],quantity=D("20"),defaults={"unit_cost":D("35"),"note":"DEMO6M sample reorder request","status":"requested","requested_by":system_user})

        total_records=(Booking.objects.filter(customer_name__startswith="Demo Guest").count()+Order.objects.filter(notes__startswith="DEMO6M").count()+Attendance.objects.filter(employee__in=employees).count())
        DemoDataRun.objects.create(key=key,description="Six months of linked demo records across all ERP modules",records_created=total_records)
        self.stdout.write(self.style.SUCCESS(f"Created six-month demo dataset. Approx. {total_records} linked records; existing non-demo records were preserved."))
