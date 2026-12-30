from django.db import transaction
from django.utils.crypto import get_random_string

from .models import CustomUser, Guardian, Student, Teacher

PROFILE_MODELS = {
    CustomUser.Role.STUDENT: Student,
    CustomUser.Role.TEACHER: Teacher,
    CustomUser.Role.GUARDIAN: Guardian,
}
# No 0/O or 1/l/I: these passwords are read aloud at the office desk.
_READABLE = "abcdefghjkmnpqrstuvwxyz23456789"


def ensure_profile(user):
    model = PROFILE_MODELS.get(user.role)
    return model.objects.get_or_create(user=user)[0] if model else None


@transaction.atomic
def register_user(form, role):
    """Save a sign-up form together with the empty profile for its role."""
    if role not in CustomUser.SELF_REGISTER_ROLES:
        raise ValueError(f"Role {role!r} cannot self-register")
    user = form.save(commit=False)
    user.role = role
    user.save()
    ensure_profile(user)
    return user


@transaction.atomic
def admit_student(form, email, phone):
    """Desk admission: create the login and the approved student. Returns (student, password)."""
    password = get_random_string(8, _READABLE)
    student = form.save(commit=False)
    student.student_id = Student.new_student_id()
    # Families without email log in by phone; .invalid can never be a real mailbox.
    email = email or f"{student.student_id}@student.invalid"
    student.user = CustomUser.objects.create_user(
        email, password, phone_number=phone, role=CustomUser.Role.STUDENT
    )
    student.profile_completed = student.is_approved = True
    student.save()
    form.save_m2m()
    return student, password


def reset_password(user):
    password = get_random_string(8, _READABLE)
    user.set_password(password)
    user.save(update_fields=["password"])
    return password
