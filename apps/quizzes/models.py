from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.academics.models import TeachingMaterial, TeachingMaterialQuerySet
from apps.core.models import TimeStampedModel

BANGLA_LETTERS = "কখগঘঙচ"


class QuizQuerySet(TeachingMaterialQuerySet):
    def for_student(self, student):
        return super().for_student(student).filter(is_published=True, is_sample=False)


class Quiz(TeachingMaterial):
    duration_minutes = models.PositiveSmallIntegerField(
        "সময় (মিনিট)", default=10, validators=[MinValueValidator(1), MaxValueValidator(300)]
    )
    starts_at = models.DateTimeField("শুরু", default=timezone.now)
    ends_at = models.DateTimeField("শেষ", null=True, blank=True, help_text="এর পরে আর অংশ নেওয়া যাবে না")
    negative_mark = models.DecimalField(
        "প্রতি ভুলে কাটা যাবে", max_digits=4, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    is_published = models.BooleanField("প্রকাশিত", default=False)
    is_sample = models.BooleanField("ওয়েবসাইটের নমুনা কুইজ", default=False)

    objects = QuizQuerySet.as_manager()

    class Meta(TeachingMaterial.Meta):
        verbose_name = "কুইজ"
        verbose_name_plural = "কুইজ"
        ordering = ["-starts_at"]

    def clean(self):
        if self.ends_at and self.starts_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "শেষ সময় শুরুর পরে হতে হবে।"})

    @property
    def total_marks(self):
        return sum(q.marks for q in self.questions.all())

    @property
    def has_started(self):
        return timezone.now() >= self.starts_at

    @property
    def has_ended(self):
        return self.ends_at is not None and timezone.now() >= self.ends_at

    @property
    def is_open(self):
        return self.is_published and self.has_started and not self.has_ended

    @property
    def is_locked(self):
        """Questions may not change once somebody has sat for the quiz."""
        return self.attempts.exists()


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField("প্রশ্ন", max_length=400)
    marks = models.PositiveSmallIntegerField("নম্বর", default=1, validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "প্রশ্ন"
        verbose_name_plural = "প্রশ্ন"
        ordering = ["pk"]

    def __str__(self):
        return self.text

    @property
    def lettered_choices(self):
        return list(zip(BANGLA_LETTERS, self.choices.all()))


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices")
    text = models.CharField("উত্তর", max_length=200)
    is_correct = models.BooleanField("সঠিক", default=False)

    class Meta:
        verbose_name = "উত্তর"
        verbose_name_plural = "উত্তর"
        ordering = ["pk"]

    def __str__(self):
        return self.text


class QuizAttempt(TimeStampedModel):
    # The page submits itself when time is up; this covers a slow connection.
    GRACE = timedelta(seconds=60)

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey("users.Student", on_delete=models.CASCADE, related_name="quiz_attempts")
    started_at = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField("প্রাপ্ত নম্বর", max_digits=6, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = "কুইজে অংশগ্রহণ"
        verbose_name_plural = "কুইজে অংশগ্রহণ"
        ordering = ["-score"]
        constraints = [models.UniqueConstraint(fields=["quiz", "student"], name="one_attempt_per_quiz")]

    @property
    def deadline(self):
        limit = self.started_at + timedelta(minutes=self.quiz.duration_minutes)
        return min(limit, self.quiz.ends_at) if self.quiz.ends_at else limit

    @property
    def is_overdue(self):
        return timezone.now() > self.deadline + self.GRACE


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="+")
    choice = models.ForeignKey(Choice, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "question"], name="one_answer_per_question")]
