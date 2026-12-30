from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm

from apps.core.admin_tools import register_all

from .models import CustomUser, Guardian, Student, Teacher


class NewUserForm(UserCreationForm):
    class Meta:
        model = CustomUser
        fields = ["email", "phone_number", "role"]


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Built on UserAdmin so passwords are hashed and never shown as plain fields."""

    add_form = NewUserForm
    ordering = ["email"]
    list_display = ["email", "phone_number", "role", "is_active", "is_staff"]
    list_filter = ["role", "is_active", "is_staff"]
    search_fields = ["email", "phone_number"]
    fieldsets = [
        (None, {"fields": ["email", "password", "phone_number", "role"]}),
        ("অনুমতি", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("সময়", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [(None, {"fields": ["email", "phone_number", "role", "password1", "password2"]})]


register_all(Teacher, Guardian, search_fields=["name", "user__email"])
register_all(Student, search_fields=["name", "student_id", "user__email", "guardian_phone"])
