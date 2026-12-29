from django.contrib.auth.views import LoginView
from django.shortcuts import redirect


def site_entry(request):
    """Send authenticated visitors (including Django admin's Visit site) to the dashboard."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    return LoginView.as_view(template_name="registration/login.html")(request)
