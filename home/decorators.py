from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def role_required(role):
    """Logged in, right role, and approved by the admin. Everybody else is stopped here."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role != role:
                raise PermissionDenied
            if not request.user.is_approved:
                return redirect("authentication")  # shows the next step or "waiting for approval"
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
