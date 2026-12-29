from django.urls import path
from . import reports as r, views as v

app_name = "bo"
urlpatterns = [
    path("purchasing/", v.purchases, name="purchases"),
    path("purchasing/add/", v.purchase_add, name="purchase_add"),
    path("purchasing/<int:pk>/", v.purchase, name="purchase"),
    path("waste/", v.waste, name="waste"),
    path("waste/add/", v.waste_add, name="waste_add"),
    path("employees/", v.employees, name="employees"),
    path("employees/add/", v.employee_edit, name="employee_add"),
    path("employees/<int:pk>/", v.employee, name="employee"),
    path("employees/<int:pk>/edit/", v.employee_edit, name="employee_edit"),
    path("attendance/", v.attendance, name="attendance"),
    path("attendance/add/", v.attendance_edit, name="attendance_add"),
    path("attendance/<int:pk>/", v.attendance_edit, name="attendance_edit"),
    path("leave/", v.leaves, name="leaves"),
    path("leave/add/", v.leave_add, name="leave_add"),
    path("leave/<int:pk>/", v.leave, name="leave"),
    path("payroll/", v.payroll, name="payroll"),
    path("payroll/<int:pk>/", v.slip, name="slip"),
    path("reports/", r.reports, name="reports"),
]
