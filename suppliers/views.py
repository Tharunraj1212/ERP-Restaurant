from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date
from core.access import can_stock, paginate
from core.erp import need, edit, delete, is_admin
from inventory.services import move_stock
from .forms import PaymentForm, PurchaseForm, SupplierForm
from .models import Purchase, Supplier

def safe_date(value):
    try:
        return parse_date(value or "")
    except ValueError:
        return None

@need(can_stock)
def supplier_list(request):
    q = request.GET.get("q", "").strip()
    rows = Supplier.objects.all()
    if q:
        rows = rows.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(products__icontains=q))
    return render(request, "suppliers/list.html", {"q": q, **paginate(request, rows)})

@need(can_stock)
def supplier_edit(request, pk=None): return edit(request, SupplierForm, pk, "suppliers:list", "Supplier")

@need(is_admin)
def supplier_delete(request, pk): return delete(request, Supplier, pk, "suppliers:list")

@need(can_stock)
def supplier_detail(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    rows = supplier.purchases.select_related("item")
    return render(request, "suppliers/detail.html", {"supplier": supplier, **paginate(request, rows)})

@need(can_stock)
def purchase_add(request):
    form = PurchaseForm(request.POST or None, initial={"supplier": request.GET.get("supplier")})
    if request.method == "POST" and form.is_valid():
        if form.used():
            messages.info(request, "That purchase was already recorded.")
            return redirect("suppliers:list")
        try:
            with transaction.atomic():
                purchase = form.save(commit=False)
                purchase.created_by = request.user
                purchase.token = form.cleaned_data["token"]
                purchase.save()
                move_stock(purchase.item_id, purchase.quantity, "purchase", request.user,
                           note=f"{purchase.supplier} {purchase.invoice_no}".strip()[:150])
                purchase.item.suppliers.add(purchase.supplier)
        except IntegrityError:
            messages.info(request, "That purchase was already recorded.")
            return redirect("suppliers:list")
        messages.success(request, "Purchase recorded and stock added.")
        return redirect("suppliers:purchase", pk=purchase.pk)
    return render(request, "erp/form.html", {"form": form, "title": "Record purchase", "back": "suppliers:list"})

@need(can_stock)
def purchase_detail(request, pk):
    with transaction.atomic():
        qs = Purchase.objects.select_for_update() if request.method == "POST" else Purchase.objects
        purchase = get_object_or_404(qs, pk=pk)
        form = PaymentForm(request.POST or None, initial={"amount": purchase.balance})
        if request.method == "POST" and form.is_valid():
            if form.used():
                messages.info(request, "That payment was already recorded.")
            elif form.cleaned_data["amount"] > purchase.balance:
                form.add_error("amount", "Amount is more than the balance due.")
            else:
                payment = form.save(commit=False)
                payment.purchase, payment.paid_by = purchase, request.user
                payment.token = form.cleaned_data["token"]
                payment.save()
                purchase.paid += payment.amount
                purchase.save(update_fields=["paid"])
                messages.success(request, "Supplier payment recorded.")
            if not form.errors:
                return redirect("suppliers:purchase", pk=pk)
    return render(request, "suppliers/purchase.html", {"p": purchase, "form": form})

@need(can_stock)
def report(request):
    start, end = safe_date(request.GET.get("from")), safe_date(request.GET.get("to"))
    rows = Purchase.objects.all()
    if start:
        rows = rows.filter(date__gte=start)
    if end:
        rows = rows.filter(date__lte=end)
    rows = (rows.values("supplier_id", "supplier__name")
            .annotate(count=Count("id"), bought=Sum("total_cost"), settled=Sum("paid"), due=Sum(F("total_cost") - F("paid")))
            .order_by("supplier__name"))
    return render(request, "suppliers/report.html", {"rows": rows, "start": start, "end": end})
