"""Template helpers, loaded everywhere through TEMPLATES['OPTIONS']['builtins']."""
from decimal import Decimal, InvalidOperation

from django import template
from django.templatetags.static import static
from django.utils import timezone
from django.utils.html import format_html

from ..text import bn_clock, to_bn_digits

register = template.Library()


@register.filter
def bn(value):
    """12 -> ১২. Safe on dates and text too."""
    return "" if value is None else to_bn_digits(value)


@register.filter
def clock(value):
    return bn_clock(value) if value else "–"


@register.filter
def localclock(value):
    """Clock time of an aware datetime in the site's time zone."""
    return bn_clock(timezone.localtime(value)) if value else "–"


@register.filter
def money(value):
    """150000 -> ৳১,৫০,০০০; Bangladeshi grouping (lakh, crore)."""
    try:
        amount = Decimal(value or 0)
    except (InvalidOperation, TypeError):
        return value
    sign = "-" if amount < 0 else ""
    whole, _, cents = f"{abs(amount):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join([*groups, tail])
    if cents != "00":
        text += f".{cents}"
    return f"{sign}৳{to_bn_digits(text)}"


@register.filter
def number(value):
    """Decimal without useless zeros, in Bangla digits: 45.00 -> ৪৫."""
    if value is None or value == "":
        return "–"
    text = f"{Decimal(value):.2f}".rstrip("0").rstrip(".")
    return to_bn_digits(text)


@register.filter
def get_item(mapping, key):
    return mapping.get(key)


@register.simple_tag
def icon(name, css=""):
    return format_html(
        '<svg class="icon {}" aria-hidden="true"><use href="{}#{}"></use></svg>', css, static("img/icons.svg"), name
    )


@register.inclusion_tag("components/avatar.html")
def avatar(person, size=""):
    """``person`` needs ``name`` and an optional ``photo``."""
    name = getattr(person, "name", "") or "?"
    photo = getattr(person, "photo", None)
    return {"name": name, "initial": name.strip()[:1] or "?", "url": photo.url if photo else None, "size": size}


@register.inclusion_tag("components/form_fields.html")
def form_fields(form):
    return {"form": form}


@register.inclusion_tag("components/empty.html")
def empty_state(text, icon_name="inbox"):
    return {"text": text, "icon_name": icon_name}
