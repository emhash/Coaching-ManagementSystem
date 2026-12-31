from django.db import models
from django.db.models import Count, Q


class AttendanceQuerySet(models.QuerySet):
    def summary(self):
        """Counts and percentage; late counts as present."""
        data = self.aggregate(
            total=Count("pk"),
            present=Count("pk", filter=Q(status="present")),
            late=Count("pk", filter=Q(status="late")),
            absent=Count("pk", filter=Q(status="absent")),
        )
        data["percent"] = round((data["present"] + data["late"]) * 100 / data["total"]) if data["total"] else None
        return data


class Attendance(models.Model):
    STATUS_CHOICES = [("present", "উপস্থিত"), ("late", "দেরি"), ("absent", "অনুপস্থিত")]

    student = models.ForeignKey("users.Student", on_delete=models.CASCADE, related_name="attendance")
    date = models.DateField("তারিখ")
    status = models.CharField("অবস্থা", max_length=10, choices=STATUS_CHOICES)
    marked_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    objects = AttendanceQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "শিক্ষার্থীদের হাজিরা"
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["student", "date"], name="one_attendance_per_day")]

    def __str__(self):
        return f"{self.student} - {self.date} - {self.get_status_display()}"
