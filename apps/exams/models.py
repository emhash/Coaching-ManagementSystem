from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.storage import private_storage
from apps.core.validators import validate_document

from .grading import grade


class Exam(TimeStampedModel):
    class Kind(models.TextChoices):
        WEEKLY = "weekly", "সাপ্তাহিক পরীক্ষা"
        MODEL = "model", "মডেল টেস্ট"
        TERM = "term", "সাময়িক পরীক্ষা"

    name = models.CharField("পরীক্ষার নাম", max_length=150)
    kind = models.CharField("ধরন", max_length=10, choices=Kind.choices, default=Kind.WEEKLY)
    out_of = models.PositiveSmallIntegerField("পূর্ণমান", default=100, validators=[MinValueValidator(1)])
    date = models.DateField("তারিখ", null=True, blank=True)
    class_level = models.ForeignKey(
        "academics.ClassLevel", on_delete=models.CASCADE, null=True, blank=True, verbose_name="শ্রেণি",
        help_text="খালি রাখলে সব শ্রেণির জন্য",
    )
    is_published = models.BooleanField(
        "ফল প্রকাশিত", default=False, help_text="প্রকাশ করলে শিক্ষার্থী ও অভিভাবক ফল দেখবে, আর নম্বর বদলানো বন্ধ হবে"
    )

    class Meta:
        verbose_name = "পরীক্ষা"
        verbose_name_plural = "পরীক্ষা"
        ordering = [models.F("date").desc(nulls_last=True), "-pk"]

    def __str__(self):
        return self.name


class Mark(TimeStampedModel):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="marks", verbose_name="পরীক্ষা")
    student = models.ForeignKey(
        "users.Student", on_delete=models.CASCADE, related_name="marks", verbose_name="শিক্ষার্থী"
    )
    subject = models.ForeignKey(
        "academics.Subject", on_delete=models.PROTECT, related_name="marks", verbose_name="বিষয়"
    )
    score = models.DecimalField("নম্বর", max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    entered_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        verbose_name = "নম্বর"
        verbose_name_plural = "নম্বর"
        ordering = ["subject__name"]
        constraints = [
            models.UniqueConstraint(fields=["exam", "student", "subject"], name="one_mark_per_exam_subject")
        ]

    def __str__(self):
        return f"{self.student} – {self.subject}: {self.score}"

    @property
    def letter(self):
        return grade(self.score, self.exam.out_of)[0]

    @property
    def point(self):
        return grade(self.score, self.exam.out_of)[1]


class ExamSchedule(TimeStampedModel):
    title = models.CharField("শিরোনাম", max_length=150)
    file = models.FileField("ফাইল", upload_to="exam_schedules", storage=private_storage, validators=[validate_document])
    batch = models.ForeignKey(
        "academics.Batch", on_delete=models.CASCADE, null=True, blank=True, verbose_name="ব্যাচ",
        help_text="খালি রাখলে সব ব্যাচ দেখবে",
    )

    class Meta:
        verbose_name = "পরীক্ষার রুটিন"
        verbose_name_plural = "পরীক্ষার রুটিন"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
