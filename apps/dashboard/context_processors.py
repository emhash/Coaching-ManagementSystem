from django.utils.functional import SimpleLazyObject

from .navigation import build_menu
from .selectors import menu_counts


def panel(request):
    """``panel_menu`` and ``panel_counts``; no query runs unless a template uses them."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_approved:
        return {}
    counts = SimpleLazyObject(lambda: menu_counts(user))
    return {
        "panel_counts": counts,
        "panel_menu": SimpleLazyObject(lambda: build_menu(user, request.path, counts)),
    }
