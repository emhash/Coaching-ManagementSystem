from apps.core.admin_tools import register_all

from .models import Exam, ExamSchedule, Mark

register_all(Exam, ExamSchedule, Mark)
