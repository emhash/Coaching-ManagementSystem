from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import AttemptAnswer, Choice, Question, QuizAttempt


class QuizError(Exception):
    """Message is safe to show to the student."""


def score_answers(questions, chosen, negative_mark=0):
    """Pure scoring. ``questions`` = [(id, marks, correct_choice_id)], ``chosen`` = {question_id: choice_id}."""
    total = Decimal(0)
    for question_id, marks, correct in questions:
        picked = chosen.get(question_id)
        if picked is None:
            continue
        total += Decimal(marks) if picked == correct else -Decimal(negative_mark)
    return max(total, Decimal(0))


def start_attempt(quiz, student):
    """Opening the quiz again returns the same attempt, so the clock cannot be restarted."""
    existing = QuizAttempt.objects.filter(quiz=quiz, student=student).first()
    if existing:
        return existing
    if not quiz.is_open:
        raise QuizError("এই কুইজ এখন খোলা নেই।")
    if not quiz.questions.exists():
        raise QuizError("এই কুইজে এখনো প্রশ্ন দেওয়া হয়নি।")
    return QuizAttempt.objects.get_or_create(quiz=quiz, student=student)[0]


@transaction.atomic
def submit_attempt(attempt, posted):
    """``posted`` is {question_id: choice_id}; anything not belonging to this quiz is ignored."""
    attempt = QuizAttempt.objects.select_for_update().select_related("quiz").get(pk=attempt.pk)
    if attempt.submitted_at:
        raise QuizError("তুমি আগেই এই কুইজ জমা দিয়েছ।")
    late = attempt.is_overdue
    questions = attempt.quiz.questions.prefetch_related("choices")
    key, chosen = [], {}
    for question in questions:
        choices = {c.pk: c for c in question.choices.all()}
        key.append((question.pk, question.marks, next((pk for pk, c in choices.items() if c.is_correct), None)))
        if not late and posted.get(question.pk) in choices:
            chosen[question.pk] = posted[question.pk]
    AttemptAnswer.objects.bulk_create(
        AttemptAnswer(attempt=attempt, question_id=q, choice_id=c) for q, c in chosen.items()
    )
    attempt.score = score_answers(key, chosen, attempt.quiz.negative_mark)
    attempt.submitted_at = timezone.now()
    attempt.save(update_fields=["score", "submitted_at", "updated_at"])
    return attempt, late


@transaction.atomic
def add_question(quiz, text, marks, options, correct_index):
    question = Question.objects.create(quiz=quiz, text=text, marks=marks)
    for index, option in enumerate(options):
        Choice.objects.create(question=question, text=option, is_correct=index == correct_index)
    return question
