from django.urls import path

from . import views

app_name = "attendance"

urlpatterns = [
    path("attendance/", views.RegisterView.as_view(), name="register"),
    path("student/<int:pk>/attendance/", views.StudentAttendanceView.as_view(), name="student"),
]
