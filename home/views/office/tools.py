"""Small helpers of the office pages."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect

PER_PAGE = 25


def need(request, permission):
    """Stops staff who may look at a page but not change it."""
    if not request.user.has_perm(permission):
        raise PermissionDenied


def staff_required(permission):
    """For office pages with their own address, like one student."""

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not request.user.is_staff:
                raise PermissionDenied
            need(request, permission)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def pages(request, rows):
    return Paginator(rows, PER_PAGE).get_page(request.GET.get('page'))


def chosen(request, name, queryset):
    """The row picked in a filter (?name=pk), or None."""
    value = request.GET.get(name, '')
    return queryset.filter(pk=value).first() if value.isdigit() else None


def delete_row(request, model, permission, text):
    """Deletes the row in POST ``id`` and returns to the same page."""
    need(request, permission)
    get_object_or_404(model, pk=request.POST.get('id')).delete()
    messages.success(request, text)
    return redirect(request.get_full_path())
