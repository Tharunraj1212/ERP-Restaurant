import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.access import can_hr, can_stock, paginate
from core.erp import edit, is_admin, need
from inventory.services import move_stock
from suppliers.models import Purchase
from .models import Attendance, Employee, Leave, PurchaseRequest, Salary, Waste

CENT = Decimal("0.01")


def form_for(model_, fields_, **widgets_):
    class F(forms.ModelForm):
        class Meta:
            model, fields = model_, fields_
            widgets = {k: forms.DateInput(attrs={"type": "date"}) if v == "date"
                       else forms.TimeInput(attrs={"type": "time"}) for k, v in widgets_.items()}
    return F


RequestForm = form_for(PurchaseRequest, ["supplier", "item", "quantity", "unit_cost", "note"])
WasteForm = form_for(Waste, ["item", "category", "quantity", "reason", "unit_cost"])
EmployeeForm = form_for(Employee, "__all__", date_of_birth="date", joined="date")
AttendanceForm = form_for(Attendance, "__all__", date="date", check_in="time", check_out="time")
LeaveForm = form_for(Leave, ["employee", "start", "end", "reason"], start="date", end="date")


def table(request, title, headers, qs, row, links=(), search=None):
    """Render a paginated list. row(obj) returns (cells, url or None)."""
    ctx = paginate(request, qs)
    return render(request, "backoffice/list.html", {
        "title": title, "headers": headers, "rows": [row(o) for o in ctx["page"]],
        "links": [(label, reverse(name)) for label, name in links], "search": search,
        "q": request.GET.get("q", ""), **ctx})


def form_page(request, form, title, back):
    return render(request, "erp/form.html", {"form": form, "title": title, "back": back})


# Module 11: purchases
@need(can_stock)
def purchases(request):
    qs = PurchaseRequest.objects.select_related("supplier", "item")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(supplier__name__icontains=q) | Q(item__name__icontains=q) | Q(status__iexact=q))
    return table(request, "Purchases", ["Number", "Supplier", "Item", "Quantity", "Total ₹", "Status"], qs,
                 lambda p: ([p.number, p.supplier, p.item, p.quantity, p.total, p.get_status_display()],
                            reverse("bo:purchase", args=[p.pk])),
                 [("New request", "bo:purchase_add")], "Supplier, item or status")


@need(can_stock)
def purchase_add(request):
    form = RequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.instance.requested_by = request.user
        form.save()
        messages.success(request, "Purchase request sent for approval.")
        return redirect("bo:purchases")
    return form_page(request, form, "New purchase request", "bo:purchases")


# action: (required status, new status, admin only)
ACTIONS = {"approve": ("requested", "approved", True), "reject": ("requested", "rejected", True),
           "order": ("approved", "ordered", False), "receive": ("ordered", "received", False),
           "cancel": ("approved", "cancelled", True)}


@need(can_stock)
def purchase(request, pk):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            with transaction.atomic():
                p = get_object_or_404(PurchaseRequest.objects.select_for_update(), pk=pk)
                old, new, admin_only = ACTIONS.get(action, (None, None, False))
                if p.status != old or (admin_only and not is_admin(request.user)):
                    messages.error(request, "That action is not allowed.")
                else:
                    if action == "receive":
                        p.purchase = Purchase.objects.create(
                            supplier=p.supplier, item=p.item, quantity=p.quantity, total_cost=p.total,
                            invoice_no=request.POST.get("invoice_no", "").strip()[:40], created_by=request.user)
                        move_stock(p.item_id, p.quantity, "purchase", request.user, note=p.number)
                        p.item.suppliers.add(p.supplier)
                    if admin_only:
                        p.decided_by = request.user
                    p.status = new
                    p.save()
                    messages.success(request, f"{p.number}: {p.get_status_display()}.")
        except IntegrityError:
            messages.error(request, "That supplier invoice number is already recorded for this item.")
        return redirect("bo:purchase", pk=pk)
    p = get_object_or_404(PurchaseRequest, pk=pk)
    buttons = [a for a, (old, _, adm) in ACTIONS.items() if p.status == old and (not adm or is_admin(request.user))]
    return render(request, "backoffice/purchase.html", {"p": p, "buttons": buttons})


# Module 12: waste
@need(can_stock)
def waste(request):
    qs = Waste.objects.select_related("item")
    return table(request, "Waste history", ["Date", "Item", "Type", "Quantity", "Reason", "Cost ₹"], qs,
                 lambda w: ([w.date, w.item, w.get_category_display(), w.quantity, w.reason, w.cost], None),
                 [("Record waste", "bo:waste_add")])


@need(can_stock)
def waste_add(request):
    form = WasteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        w = form.save(commit=False)
        if not w.unit_cost:
            last = Purchase.objects.filter(item=w.item).order_by("-date", "-id").first()
            w.unit_cost = (last.total_cost / last.quantity).quantize(CENT) if last else Decimal(0)
        w.cost = (w.unit_cost * w.quantity).quantize(CENT)
        w.recorded_by = request.user
        try:
            with transaction.atomic():
                move_stock(w.item_id, -w.quantity, "use", request.user, note=f"Waste: {w.reason}"[:150])
                w.save()
        except ValidationError as e:
            form.add_error("quantity", e)
        else:
            messages.success(request, "Waste recorded and stock reduced.")
            return redirect("bo:waste")
    return form_page(request, form, "Record waste", "bo:waste")


# Module 13: employees
@need(can_hr)
def employees(request):
    qs = Employee.objects.all()
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(department__icontains=q) | Q(designation__icontains=q)
                       | Q(phone__icontains=q) | Q(status__iexact=q))
    return table(request, "Employees", ["ID", "Name", "Department", "Designation", "Phone", "Status"], qs,
                 lambda e: ([e.code, e.name, e.department, e.designation, e.phone, e.get_status_display()],
                            reverse("bo:employee", args=[e.pk])),
                 [("Register employee", "bo:employee_add")], "Name, department, status")


@need(can_hr)
def employee_edit(request, pk=None):
    return edit(request, EmployeeForm, pk, "bo:employees", "Employee")


@need(can_hr)
def employee(request, pk):
    e = get_object_or_404(Employee, pk=pk)
    return render(request, "backoffice/employee.html", {"e": e, "salaries": e.salaries.all()[:12]})


# Module 14: attendance, leave, payroll
@need(can_hr)
def attendance(request):
    qs = Attendance.objects.select_related("employee")
    return table(request, "Attendance", ["Date", "Employee", "Status", "In", "Out", "Overtime h"], qs,
                 lambda a: ([a.date, a.employee, a.get_status_display(), a.check_in or "-", a.check_out or "-",
                             a.overtime_hours], reverse("bo:attendance_edit", args=[a.pk])),
                 [("Mark attendance", "bo:attendance_add"), ("Leave requests", "bo:leaves")])


@need(can_hr)
def attendance_edit(request, pk=None):
    return edit(request, AttendanceForm, pk, "bo:attendance", "Attendance")


@need(can_hr)
def leaves(request):
    qs = Leave.objects.select_related("employee")
    return table(request, "Leave requests", ["Employee", "From", "To", "Reason", "Status"], qs,
                 lambda x: ([x.employee, x.start, x.end, x.reason, x.get_status_display()],
                            reverse("bo:leave", args=[x.pk])),
                 [("New leave", "bo:leave_add")])


@need(can_hr)
def leave_add(request):
    return edit(request, LeaveForm, None, "bo:leaves", "Leave request")


@need(can_hr)
def leave(request, pk):
    with transaction.atomic():
        x = get_object_or_404(Leave.objects.select_for_update(), pk=pk)
        decision = request.POST.get("status")
        if request.method == "POST" and x.status == "pending" and decision in ("approved", "rejected"):
            x.status = decision
            x.save(update_fields=["status"])
            if decision == "approved":
                for n in range((x.end - x.start).days + 1):
                    Attendance.objects.update_or_create(
                        employee=x.employee, date=x.start + timedelta(n),
                        defaults={"status": "leave", "check_in": None, "check_out": None, "overtime_hours": 0})
            return redirect("bo:leaves")
    return render(request, "backoffice/leave.html", {"x": x})


@transaction.atomic
def run_payroll(month):
    """Create or recalculate unpaid salaries. Paid ones are never changed."""
    days = calendar.monthrange(month.year, month.month)[1]
    end = month.replace(day=days)
    for e in Employee.objects.select_for_update().filter(status="active", joined__lte=end):
        if Salary.objects.filter(employee=e, month=month, paid_on__isnull=False).exists():
            continue
        records = e.attendance.filter(date__range=(month, end))
        unpaid = records.filter(status="absent", date__gte=e.joined).count() + max((e.joined - month).days, 0)
        hours = records.aggregate(v=Sum("overtime_hours"))["v"] or Decimal(0)
        overtime = (hours * e.overtime_rate).quantize(CENT, ROUND_HALF_UP)
        cut = (e.basic * unpaid / days).quantize(CENT, ROUND_HALF_UP)
        net = max(e.basic + e.allowances + overtime - e.deductions - cut, Decimal(0))
        Salary.objects.update_or_create(employee=e, month=month, defaults={
            "basic": e.basic, "allowances": e.allowances, "deductions": e.deductions,
            "overtime_pay": overtime, "absent_deduction": cut, "net": net})


@need(can_hr)
def payroll(request):
    if request.method == "POST":
        try:
            year, month = map(int, request.POST.get("month", "").split("-"))
            run_payroll(date(year, month, 1))
            messages.success(request, "Payroll calculated.")
        except ValueError:
            messages.error(request, "Choose a month.")
        return redirect("bo:payroll")
    ctx = paginate(request, Salary.objects.select_related("employee"))
    return render(request, "backoffice/payroll.html", ctx)


@need(can_hr)
def slip(request, pk):
    with transaction.atomic():
        s = get_object_or_404(Salary.objects.select_for_update(), pk=pk)
        if request.method == "POST" and not s.paid_on:
            method = request.POST.get("method")
            if method in ("Cash", "UPI", "Bank transfer"):
                s.paid_on, s.method = date.today(), method
                s.reference = request.POST.get("reference", "")[:60]
                s.save()
                messages.success(request, "Salary payment recorded.")
            return redirect("bo:slip", pk=pk)
    return render(request, "backoffice/slip.html", {"s": s})
