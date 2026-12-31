"""Monthly attendance sheet."""
from .models import Attendance


def month_sheet(students, month):
    """(days with a register, rows). A row is (student, [status or ""], present days, absent days)."""
    students = list(students)
    records = Attendance.objects.filter(student__in=students, date__year=month.year, date__month=month.month)
    marks = {(r.student_id, r.date): r.status for r in records}
    days = sorted({day for _, day in marks})
    rows = []
    for student in students:
        line = [marks.get((student.pk, day), "") for day in days]
        rows.append((student, line, sum(s in ("present", "late") for s in line), line.count("absent")))
    return days, rows
