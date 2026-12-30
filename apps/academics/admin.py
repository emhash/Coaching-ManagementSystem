from apps.core.admin_tools import register_all

from .models import Batch, ClassLevel, Homework, HomeworkSubmission, RoutineSlot, Shift, StudyNote, Subject

register_all(Batch, ClassLevel, Homework, HomeworkSubmission, RoutineSlot, Shift, StudyNote, Subject)
