"""Pluggable SMS.

Write a class with ``send(phone, text)`` for your gateway and put its dotted path in
``SMS_BACKEND``. While that setting is empty ``sms_enabled()`` is False and the
interface hides every SMS option.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class ConsoleBackend:
    """Development backend: writes to the log and sends nothing."""

    def send(self, phone, text):
        logger.warning("SMS to %s: %s", phone, text)


def sms_enabled():
    return bool(settings.SMS_BACKEND)


def send_sms(phone, text):
    """Return True when handed to the gateway. A gateway failure never breaks the page."""
    if not (sms_enabled() and phone):
        return False
    try:
        import_string(settings.SMS_BACKEND)().send(phone, text)
    except Exception:
        logger.exception("SMS sending failed")
        return False
    return True
