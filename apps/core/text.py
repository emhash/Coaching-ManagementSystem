"""Bangla/English digit helpers and Bangladeshi phone numbers. No Django needed."""
import re

_TO_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_TO_EN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_BD_MOBILE = re.compile(r"01[3-9]\d{8}")


def to_bn_digits(value):
    return str(value).translate(_TO_BN)


def to_en_digits(value):
    return str(value).translate(_TO_EN)


def normalize_bd_phone(value):
    """'+880 1521-225198', '০১৫২১২২৫১৯৮' -> '01521225198'. None when invalid."""
    digits = re.sub(r"[\s\-()+]", "", to_en_digits(value or ""))
    if digits.startswith("880"):
        digits = digits[2:]
    return digits if _BD_MOBILE.fullmatch(digits) else None


def bn_clock(value):
    """time(16, 30) -> 'বিকাল ৪:৩০', the way people say it."""
    hour = value.hour
    parts = [(4, "রাত"), (6, "ভোর"), (12, "সকাল"), (15, "দুপুর"), (18, "বিকাল"), (20, "সন্ধ্যা"), (24, "রাত")]
    part = next(name for end, name in parts if hour < end)
    return f"{part} {to_bn_digits(f'{hour % 12 or 12}:{value.minute:02d}')}"
