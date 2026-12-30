"""Who may see whose data. Views and file downloads all ask here."""
from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import CustomUser, Student

Role = CustomUser.Role


def visible_students(user):
    """Every student whose study record this user may open."""
    students = Student.objects.select_related("user", "class_level", "batch", "batch__shift")
    if user.is_manager:
        return students
    profile = user.profile
    if not profile or not profile.is_approved:
        return students.none()
    if user.role == Role.STUDENT:
        return students.filter(pk=profile.pk)
    if user.role == Role.GUARDIAN:
        return students.filter(guardians=profile)
    if user.role == Role.TEACHER:
        return students.filter(pk__in=Student.objects.taught_by(profile).values("pk"))
    return students.none()


def get_visible_student(user, pk):
    return get_object_or_404(visible_students(user), pk=pk)


def can_see_fees(user):
    """Fees are between the family and the office; teachers do not see them."""
    return user.is_manager or user.role in (Role.STUDENT, Role.GUARDIAN)


def require(condition):
    """404 instead of 403, so nobody learns that a hidden record exists."""
    if not condition:
        raise Http404
