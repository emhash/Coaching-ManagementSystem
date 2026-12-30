from .models import RoutineSlot


def slots_for_teacher(teacher):
    return RoutineSlot.objects.filter(teacher=teacher).select_related("batch__shift", "class_level", "subject")


def slots_for_student(student):
    if not (student.batch_id and student.class_level_id):
        return RoutineSlot.objects.none()
    return RoutineSlot.objects.filter(
        batch=student.batch_id, class_level=student.class_level_id, subject__in=student.subjects.all()
    ).select_related("subject", "teacher", "batch")


def on_day(slots, day):
    return [slot for slot in slots if slot.runs_on(day)]
