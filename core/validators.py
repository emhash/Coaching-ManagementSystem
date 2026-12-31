from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from .text import normalize_bd_phone

DOCUMENT_TYPES = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".jpg", ".jpeg", ".png", ".webp"}


def validate_document(upload):
    if Path(upload.name).suffix.lower() not in DOCUMENT_TYPES:
        raise ValidationError("শুধু PDF, Word, PowerPoint, Excel বা ছবি দেওয়া যাবে।")
    try:
        size = upload.size
    except FileNotFoundError:
        return
    if size > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ValidationError(f"ফাইলটি {settings.MAX_UPLOAD_MB} MB এর বেশি। ছোট করে আবার দিন।")


def clean_bd_phone(value):
    """Return 01XXXXXXXXX, or raise. Empty stays empty."""
    if not value:
        return value
    phone = normalize_bd_phone(value)
    if phone is None:
        raise ValidationError("১১ সংখ্যার সঠিক মোবাইল নম্বর দিন, যেমন 01712345678")
    return phone
