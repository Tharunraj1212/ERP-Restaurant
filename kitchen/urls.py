from django.urls import path
from . import views
app_name = "kitchen"
urlpatterns = [
    path("", views.kot_board, name="board"),
    path("<int:pk>/status/", views.update_status, name="status"),
]
