"""Template filters, available in every template without {% load %}."""
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from django import template
from django.utils import timezone

from core.text import bn_clock, normalize_bd_phone, to_bn_digits

register = template.Library()


@register.filter
def bn(value):
    """12 -> ১২"""
    return "" if value is None else to_bn_digits(value)


@register.filter
def clock(value):
    """Time or datetime -> বিকাল ৪:৩০"""
    if not value:
        return "–"
    return bn_clock(timezone.localtime(value) if hasattr(value, "tzinfo") and hasattr(value, "date") else value)


@register.filter
def ago(value):
    """Datetime -> ৩ বছর আগে (the largest unit only)"""
    if not value:
        return "–"
    seconds = (timezone.now() - value).total_seconds()
    for size, name in ((31536000, "বছর"), (2592000, "মাস"), (86400, "দিন"), (3600, "ঘণ্টা"), (60, "মিনিট")):
        if seconds >= size:
            return f"{to_bn_digits(int(seconds // size))} {name} আগে"
    return "এইমাত্র"


@register.filter
def money(value):
    """150000 -> ৳১,৫০,০০০"""
    try:
        amount = Decimal(value or 0)
    except (InvalidOperation, TypeError):
        return value
    whole, _, cents = f"{abs(amount):.2f}".partition(".")
    head, groups = whole[:-3], [whole[-3:]]
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join(groups) + (f".{cents}" if cents != "00" else "")
    return f"{'-' if amount < 0 else ''}৳{to_bn_digits(text)}"


@register.filter
def number(value):
    """45.00 -> ৪৫"""
    if value in (None, ""):
        return "–"
    return to_bn_digits(f"{Decimal(value):.2f}".rstrip("0").rstrip("."))


@register.filter
def picture(person):
    """Profile photo URL, or the default picture when the file is missing."""
    photo = getattr(person, "profile_pic", None)
    if photo and photo.storage.exists(photo.name):
        return photo.url
    return "/media/avatar.png"


@register.filter
def whatsapp(phone, text=""):
    """Link that opens a WhatsApp chat with the text already written. Empty for a wrong number."""
    number = normalize_bd_phone(phone)
    return f"https://wa.me/88{number}?text={quote(str(text))}" if number else ""


@register.filter
def split(text):
    """"a b c" -> ["a", "b", "c"], for short fixed lists in a template"""
    return text.split()


@register.filter
def percent(value, total):
    """Width of a bar: 30 of 40 -> 75"""
    return max(0, min(100, round(float(value or 0) * 100 / float(total)))) if total else 0


@register.simple_tag(takes_context=True)
def query(context, **changes):
    """The current ?a=1&b=2 with some keys changed, for paging and filters."""
    params = context["request"].GET.copy()
    for key, value in changes.items():
        params[key] = value
    return "?" + params.urlencode()
