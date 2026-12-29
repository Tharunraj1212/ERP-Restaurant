"""Module 15. Every report is built from database rows; nothing is hard-coded."""
from django.core.exceptions import PermissionDenied
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook

from billing.models import Bill, Payment
from bookings.models import Booking
from core.access import can_bill, can_hr, can_stock
from core.erp import is_admin
from inventory.models import Item
from orders.models import Order
from suppliers.models import Purchase, SupplierPayment
from suppliers.views import safe_date
from .models import Attendance, Employee, Salary, Waste

GROUPS = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth}


def total(qs, field):
    return qs.aggregate(v=Sum(field))["v"] or 0


def sales(a, b, group):
    rows = (Bill.objects.filter(status="paid", created_at__date__range=(a, b))
            .annotate(p=GROUPS[group]("created_at")).values("p")
            .annotate(n=Count("id"), t=Sum("tax"), v=Sum("total")).order_by("p"))
    return ["Period starting", "Bills", "Tax ₹", "Sales ₹"], [[r["p"].date(), r["n"], r["t"], r["v"]] for r in rows]


def profit(a, b, group):
    income = total(Payment.objects.filter(created_at__date__range=(a, b)), "amount")
    supplies = total(SupplierPayment.objects.filter(created_at__date__range=(a, b)), "amount")
    wages = total(Salary.objects.filter(paid_on__range=(a, b)), "net")
    wasted = total(Waste.objects.filter(date__range=(a, b)), "cost")
    return ["Cash-basis line", "₹"], [["Payments received", income], ["Supplier payments", supplies],
            ["Salaries paid", wages], ["Profit / loss", income - supplies - wages],
            ["Memo: waste cost (not deducted again)", wasted]]


def bookings(a, b, group):
    qs = Booking.objects.filter(date__range=(a, b)).values("date", "status").annotate(n=Count("id")).order_by("date")
    return ["Date", "Status", "Bookings"], [[r["date"], r["status"], r["n"]] for r in qs]


def orders(a, b, group):
    qs = Order.objects.filter(created_at__date__range=(a, b)).select_related("table")
    return ["Order", "Date", "Type", "Status"], [[o.order_number, timezone.localtime(o.created_at).date(),
            o.get_order_type_display(), o.get_status_display()] for o in qs]


def payments(a, b, group):
    qs = Payment.objects.filter(created_at__date__range=(a, b)).select_related("bill")
    return ["Receipt", "Date", "Bill", "Method", "₹"], [[p.number, timezone.localtime(p.created_at).date(),
            p.bill.number, p.get_method_display(), p.amount] for p in qs]


def inventory(a, b, group):
    return ["Item", "Unit", "Stock now", "Minimum", "Low"], [[i.name, i.unit, i.quantity, i.minimum,
            "Yes" if i.is_low else ""] for i in Item.objects.filter(is_active=True)]


def purchases(a, b, group):
    qs = Purchase.objects.filter(date__range=(a, b)).select_related("supplier", "item")
    return ["Date", "Supplier", "Item", "Qty", "Cost ₹", "Paid ₹"], [[p.date, p.supplier.name, p.item.name,
            p.quantity, p.total_cost, p.paid] for p in qs]


def suppliers(a, b, group):
    qs = (Purchase.objects.filter(date__range=(a, b)).values("supplier__name")
          .annotate(c=Sum("total_cost"), p=Sum("paid"), d=Sum(F("total_cost") - F("paid"))).order_by("supplier__name"))
    return ["Supplier", "Bought ₹", "Paid ₹", "Due ₹"], [[r["supplier__name"], r["c"], r["p"], r["d"]] for r in qs]


def employees(a, b, group):
    return ["ID", "Name", "Department", "Designation", "Joined", "Status"], [[e.code, e.name, e.department,
            e.designation, e.joined, e.get_status_display()] for e in Employee.objects.all()]


def attendance(a, b, group):
    data = {}
    for r in Attendance.objects.filter(date__range=(a, b)).select_related("employee"):
        row = data.setdefault(r.employee_id, [str(r.employee), 0, 0, 0, 0])
        row[["present", "absent", "leave"].index(r.status) + 1] += 1
        row[4] += r.overtime_hours
    return ["Employee", "Present", "Absent", "Leave", "Overtime h"], list(data.values())


def payroll(a, b, group):
    qs = Salary.objects.filter(month__range=(a.replace(day=1), b)).select_related("employee")
    return ["Month", "Employee", "Net ₹", "Paid on"], [[s.month, str(s.employee), s.net, s.paid_on or "Unpaid"] for s in qs]


def waste(a, b, group):
    qs = (Waste.objects.filter(date__range=(a, b)).annotate(p=GROUPS[group]("date"))
          .values("p", "item__name").annotate(q=Sum("quantity"), c=Sum("cost")).order_by("p"))
    return ["Period starting", "Item", "Quantity", "Cost ₹"], [[r["p"], r["item__name"], r["q"], r["c"]] for r in qs]


REPORTS = {"sales": (sales, can_bill), "profit": (profit, is_admin), "bookings": (bookings, is_admin),
           "orders": (orders, can_bill), "payments": (payments, can_bill), "inventory": (inventory, can_stock),
           "purchases": (purchases, can_stock), "suppliers": (suppliers, can_stock), "waste": (waste, can_stock),
           "employees": (employees, can_hr), "attendance": (attendance, can_hr), "payroll": (payroll, can_hr)}


@login_required
def reports(request):
    allowed = [k for k, (_, test) in REPORTS.items() if test(request.user)]
    kind = request.GET.get("kind") or (allowed[0] if allowed else "")
    if kind not in allowed:
        raise PermissionDenied
    today = timezone.localdate()
    a = safe_date(request.GET.get("from")) or today.replace(day=1)
    b = safe_date(request.GET.get("to")) or today
    group = request.GET.get("group") if request.GET.get("group") in GROUPS else "day"
    headers, rows = REPORTS[kind][0](a, b, group)
    if request.GET.get("format") == "xlsx":
        book = Workbook()
        sheet = book.active
        for row in [headers, *rows]:
            sheet.append(row)
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":  # never let typed text run as a formula
                    cell.data_type = "s"
        response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="{kind}-{a}-{b}.xlsx"'
        book.save(response)
        return response
    chart = []
    if kind == "sales" and rows:
        top = max(r[3] for r in rows) or 1
        chart = [(r[0], r[3], int(r[3] * 100 / top)) for r in rows]
    return render(request, "backoffice/reports.html", {"kind": kind, "kinds": allowed, "start": a, "end": b,
                  "group": group, "headers": headers, "rows": rows, "chart": chart})
