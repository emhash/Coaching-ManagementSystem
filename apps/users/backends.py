from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from apps.core.text import normalize_bd_phone


class EmailOrPhoneBackend(ModelBackend):
    """Log in with email or mobile number.

    Siblings may share a phone number, so every matching account is tried and the
    password decides which one it is.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        username = username or kwargs.get("email")
        if not username or password is None:
            return None
        User = get_user_model()
        condition = Q(email__iexact=username.strip())
        phone = normalize_bd_phone(username)
        if phone:
            condition |= Q(phone_number=phone)
        matches = [
            user for user in User.objects.filter(condition)
            if user.check_password(password) and self.user_can_authenticate(user)
        ]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            User().set_password(password)  # same response time for unknown accounts
        return None  # two accounts with the same phone and password: email is needed
