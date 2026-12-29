"""Role checks and helpers shared by Modules 8-10."""
import uuid
from django import forms
from django.core.paginator import Paginator
from core.erp import is_admin, roles

def can_bill(u): return is_admin(u) or "cashier" in roles(u)
def can_stock(u): return is_admin(u) or "inventory" in roles(u)

def can_hr(u): return is_admin(u) or "hr" in roles(u)

def paginate(request, qs, per=15):
    params = request.GET.copy()
    params.pop("page", None)
    return {"page": Paginator(qs, per).get_page(request.GET.get("page")), "qs": params.urlencode()}

class TokenForm(forms.ModelForm):
    """A hidden one-time token stops double taps and resubmits creating duplicates."""
    token = forms.UUIDField(widget=forms.HiddenInput, initial=uuid.uuid4)

    def used(self):
        return self._meta.model.objects.filter(token=self.cleaned_data["token"]).exists()
