from functools import wraps
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

# Override these in settings.py to match your Module 1 role names (lowercase).
STAFF = getattr(settings, "ERP_STAFF_ROLES", {"admin", "manager", "receptionist", "waiter", "chef", "cashier"})
BOOKERS = getattr(settings, "ERP_BOOKING_ROLES", {"admin", "manager", "receptionist"})

def roles(user):
    found = {g.name.lower() for g in user.groups.all()}
    for holder in (user, getattr(user, "profile", None)):
        role = getattr(holder, "role", None)
        if role:
            found.add(str(getattr(role, "name", role)).lower())
    return found

def is_admin(u): return u.is_superuser or "admin" in roles(u)
def is_staff_member(u): return is_admin(u) or bool(roles(u) & set(STAFF))
def can_book(u): return is_admin(u) or bool(roles(u) & set(BOOKERS))

def need(test):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(request, *args, **kwargs):
            if not test(request.user):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapped
    return decorator

def edit(request, form_class, pk, back, title):
    obj = get_object_or_404(form_class._meta.model, pk=pk) if pk else None
    form = form_class(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{title} saved.")
        return redirect(back)
    return render(request, "erp/form.html", {"form": form, "title": title, "back": back})

def delete(request, model, pk, back):
    obj = get_object_or_404(model, pk=pk)
    if request.method == "POST":
        try:
            obj.delete()
            messages.success(request, "Deleted.")
        except ProtectedError:
            messages.error(request, "Cannot delete: other records still use this.")
        return redirect(back)
    return render(request, "erp/delete.html", {"obj": obj, "back": back})
