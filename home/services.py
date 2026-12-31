"""Rules that several pages share."""
from django.db import transaction
from django.utils import timezone

from core.grading import gpa, rank
from users.models import AttemptAnswer, Guardian, MarksOfStudent, QuizAttempt, Student, Teacher

PROFILE_MODELS = {"student": Student, "teacher": Teacher, "guardian": Guardian}


def make_profile(user):
    return PROFILE_MODELS[user.role].objects.get_or_create(user=user)[0]


# --- Results ---------------------------------------------------------------------
def result_of(student, exam):
    """Marks, total, GPA and class position of one student in one exam; None without marks."""
    marks = list(MarksOfStudent.objects.filter(std=student, exam_type=exam).select_related("exam_type").order_by("subject"))
    if not marks:
        return None
    totals = {}
    classmates = MarksOfStudent.objects.filter(exam_type=exam, std__class_subjects=student.class_subjects_id)
    for std, mark in classmates.values_list("std", "mark"):
        totals[std] = totals.get(std, 0) + mark
    points = [m.the_point for m in marks]
    return {
        "exam": exam, "marks": marks, "total": sum(m.mark for m in marks), "full": exam.out_of * len(marks),
        "gpa": gpa(points), "passed": 0 not in points,
        "position": rank(totals)[student.pk], "candidates": len(totals),
    }


# --- Quiz ------------------------------------------------------------------------
class QuizError(Exception):
    """The message can be shown to the student."""


def start_quiz(quiz, student):
    """Opening a quiz again gives the same attempt, so the clock cannot be restarted."""
    attempt = QuizAttempt.objects.filter(quiz=quiz, student=student).first()
    if attempt is None:
        if quiz.state != "open":
            raise QuizError("এই কুইজ এখন খোলা নেই।")
        attempt, _ = QuizAttempt.objects.get_or_create(quiz=quiz, student=student)
    return attempt


@transaction.atomic
def submit_quiz(attempt, picked):
    """``picked`` is {question uid: answer uid}. Returns True when it came too late to count."""
    attempt = QuizAttempt.objects.select_for_update().select_related("quiz").get(pk=attempt.pk)
    if attempt.submitted_at:
        raise QuizError("তুমি আগেই এই কুইজ জমা দিয়েছ।")
    late, score, rows = attempt.is_overdue, 0, []
    for question in attempt.quiz.questions:
        answers = {str(a.pk): a for a in question.question.all()}
        answer = None if late else answers.get(picked.get(str(question.pk)))
        if answer:
            rows.append(AttemptAnswer(attempt=attempt, question=question, answer=answer))
            score += question.mark if answer.is_correct else 0
    AttemptAnswer.objects.bulk_create(rows)
    attempt.score, attempt.submitted_at = score, timezone.now()
    attempt.save(update_fields=["score", "submitted_at", "updated_at"])
    return late
