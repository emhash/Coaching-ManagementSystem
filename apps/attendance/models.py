from django.db import models

from apps.core.models import TimeStampedModel


class Attendance(TimeStampedModel):
    class Status(models.TextChoices):
        PRESENT = "present", "উপস্থিত"
        LATE = "late", "দেরি"
        ABSENT = "absent", "অনুপস্থিত"

    student = models.ForeignKey(
        "users.Student", on_delete=models.CASCADE, related_name="attendance", verbose_name="শিক্ষার্থী"
    )
    date = models.DateField("তারিখ")
    status = models.CharField("অবস্থা", max_length=10, choices=Status.choices)
    marked_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        verbose_name = "হাজিরা"
        verbose_name_plural = "হাজিরা"
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["student", "date"], name="one_attendance_per_day")]

    def __str__(self):
        return f"{self.student} – {self.date} – {self.get_status_display()}"
