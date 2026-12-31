"""Rules that several pages share."""
import secrets

from django.db import transaction
from django.utils import timezone

from core.grading import gpa, rank
from core.text import to_bn_digits
from fees.services import make_admission_fee
from users.models import AttemptAnswer, CustomUser, Guardian, MarksOfStudent, QuizAttempt, Student, Teacher

PROFILE_MODELS = {"student": Student, "teacher": Teacher, "guardian": Guardian}


def make_profile(user):
    return PROFILE_MODELS[user.role].objects.get_or_create(user=user)[0]


# --- Office: accounts ---------------------------------------------------------------
EASY_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # without 0/o, 1/l/i: people copy this from paper


def new_password():
    return "".join(secrets.choice(EASY_LETTERS) for _ in range(8))


def reset_password(user):
    """Sets a new password and returns it, to be shown once."""
    password = new_password()
    user.set_password(password)
    user.save(update_fields=["password"])
    return password


@transaction.atomic
def admit_student(form, phone, email=""):
    """Admission at the office desk: the account, the student and the admission fee together.

    Returns (student, password). Login works with the phone number, so the email may be missing.
    """
    password = new_password()
    user = CustomUser.objects.create_user(
        email or f"{phone}.{secrets.token_hex(3)}{NO_EMAIL}", password, phone_number=phone, role="student"
    )
    form.instance.user = user
    form.instance.basic_step_of_reg = form.instance.choose_subjects = form.instance.s_approval = True
    student = form.save()
    make_admission_fee(student, timezone.localdate())
    return student, password


NO_EMAIL = "@no-email.invalid"  # placeholder for people without an email address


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
        "full_bn": to_bn_digits(exam.out_of * len(marks)), "candidates_bn": f"{to_bn_digits(len(totals))} জনের মধ্যে",
    }


def merit_list(exam, class_name):
    """(subject names, rows) with the best student first. Rows have marks in the order of the subjects."""
    marks = MarksOfStudent.objects.filter(exam_type=exam, std__class_subjects=class_name).select_related(
        "exam_type", "std__batch__shift"
    )
    subjects, students = sorted({m.subject for m in marks}), {}
    for mark in marks:
        students.setdefault(mark.std, {})[mark.subject] = mark
    totals = {student: sum(m.mark for m in own.values()) for student, own in students.items()}
    position = rank(totals)
    rows = [{
        "student": student, "marks": [own.get(name) for name in subjects], "total": totals[student],
        "full": exam.out_of * len(own), "gpa": gpa([m.the_point for m in own.values()]),
        "passed": all(m.the_point for m in own.values()), "position": position[student],
    } for student, own in students.items()]
    return subjects, sorted(rows, key=lambda row: (row["position"], str(row["student"])))


def progress_of(student):
    """[(exam, percent)] of the published exams, oldest first."""
    sums = {}
    marks = MarksOfStudent.objects.filter(std=student, exam_type__is_published=True).select_related("exam_type")
    for mark in marks:
        got, full = sums.get(mark.exam_type, (0, 0))
        sums[mark.exam_type] = got + mark.mark, full + mark.exam_type.out_of
    return [(exam, round(got * 100 / full)) for exam, (got, full) in sorted(sums.items(), key=lambda row: row[0].pk)]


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
