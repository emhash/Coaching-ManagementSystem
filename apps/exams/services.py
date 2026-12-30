from django.db import transaction
from django.db.models import Q, Sum

from .grading import gpa, grade, rank
from .models import Exam, ExamSchedule, Mark


@transaction.atomic
def save_marks(exam, subject, scores, entered_by):
    """``scores`` is {student: Decimal or None}. None clears a mark entered by mistake."""
    for student, score in scores.items():
        key = {"exam": exam, "student": student, "subject": subject}
        if score is None:
            Mark.objects.filter(**key).delete()
        else:
            Mark.objects.update_or_create(**key, defaults={"score": score, "entered_by": entered_by})


def positions(exam, student):
    """Merit position by total marks among classmates (same class, every batch)."""
    totals = dict(
        Mark.objects.filter(exam=exam, student__class_level=student.class_level_id)
        .order_by().values_list("student").annotate(Sum("score"))
    )
    return rank(totals).get(student.pk), len(totals)


def report_card(exam, student):
    marks = list(Mark.objects.filter(exam=exam, student=student).select_related("subject", "exam"))
    if not marks:
        return None
    position, out_of = positions(exam, student)
    points = [m.point for m in marks]
    total, full = sum(m.score for m in marks), exam.out_of * len(marks)
    average = gpa(points)
    return {
        "exam": exam, "marks": marks, "total": total, "full": full, "gpa": average,
        "passed": 0 not in points,
        "letter": grade(total, full)[0] if 0 not in points else "F",
        "position": position, "candidates": out_of,
    }


def published_results(student):
    exams = Exam.objects.filter(is_published=True, marks__student=student).distinct()
    return [report_card(exam, student) for exam in exams]


def merit_list(exam, class_level):
    """Rows for the office: every candidate of one class with total, GPA and position."""
    marks = Mark.objects.filter(exam=exam, student__class_level=class_level).select_related(
        "student__batch", "subject", "exam"
    )
    rows = {}
    for mark in marks:
        rows.setdefault(mark.student, []).append(mark)
    places = rank({student: sum(m.score for m in items) for student, items in rows.items()})
    return sorted(
        (
            {
                "student": student, "position": places[student], "total": sum(m.score for m in items),
                "gpa": gpa([m.point for m in items]), "subjects": len(items),
                "failed": sum(m.point == 0 for m in items),
            }
            for student, items in rows.items()
        ),
        key=lambda row: row["position"],
    )


def schedules_for(student):
    return ExamSchedule.objects.filter(Q(batch__isnull=True) | Q(batch=student.batch_id))
