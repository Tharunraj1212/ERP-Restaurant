from django import forms
from .models import Booking, free_tables

class BookingForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ["customer_name", "phone", "date", "time", "duration", "guests", "source", "table", "status"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}

class OnlineForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ["customer_name", "phone", "date", "time", "guests"]
        widgets = BookingForm.Meta.widgets

    def clean(self):
        data = super().clean()
        d, t, g = data.get("date"), data.get("time"), data.get("guests")
        if d and t and g and not free_tables(d, t, g).exists():
            raise forms.ValidationError("No table is free for that time and party size.")
        return data

class AvailabilityForm(forms.Form):
    date = forms.DateField()
    time = forms.TimeField()
    guests = forms.IntegerField(min_value=1)
    duration = forms.IntegerField(min_value=30, max_value=360)
    exclude = forms.IntegerField(required=False)
