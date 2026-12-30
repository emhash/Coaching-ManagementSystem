from apps.core.admin_tools import register_all

from .models import Feedback, LeaveApplication, Message, Notice

register_all(Feedback, LeaveApplication, Message, Notice)
