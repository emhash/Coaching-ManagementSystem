from django.db import transaction
from django.db.models import Count, Q

from apps.core.sms import send_sms

from .models import Attendance

Status = Attendance.Status


@transaction.atomic
def save_attendance(day, statuses, marked_by):
    """``statuses`` is {student: status}. Saving a day twice corrects it. Returns newly absent students."""
    before = dict(Attendance.objects.filter(date=day, student__in=statuses).values_list("student", "status"))
    for student, status in statuses.items():
        Attendance.objects.update_or_create(
            student=student, date=day, defaults={"status": status, "marked_by": marked_by}
        )
    return [s for s, status in statuses.items() if status == Status.ABSENT and before.get(s.pk) != Status.ABSENT]


def notify_absent(students, day, centre):
    """Tell guardians by SMS. Returns how many messages the gateway accepted."""
    return sum(
        send_sms(s.guardian_phone, f"{s.name} আজ {day:%d/%m/%Y} কোচিংয়ে অনুপস্থিত। - {centre}") for s in students
    )


def summary(queryset):
    """Counts and percentage. Late counts as present."""
    data = queryset.aggregate(
        total=Count("pk"),
        present=Count("pk", filter=Q(status=Status.PRESENT)),
        late=Count("pk", filter=Q(status=Status.LATE)),
        absent=Count("pk", filter=Q(status=Status.ABSENT)),
    )
    came = data["present"] + data["late"]
    data["percent"] = round(came * 100 / data["total"]) if data["total"] else None
    return data
