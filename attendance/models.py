from django.core.exceptions import ValidationError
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


class AbsenceQuerySet(models.QuerySet):
    def on(self, day):
        return self.filter(from_date__lte=day, to_date__gte=day)


class AbsenceNote(models.Model):
    """The student or guardian tells beforehand that the student will not come."""

    student = models.ForeignKey(
        "users.Student", on_delete=models.CASCADE, related_name="absence_notes", verbose_name="শিক্ষার্থী"
    )
    from_date = models.DateField("কবে থেকে")
    to_date = models.DateField("কবে পর্যন্ত")
    reason = models.CharField("কারণ", max_length=250)
    sent_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    is_seen = models.BooleanField("অফিস দেখেছে", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AbsenceQuerySet.as_manager()

    class Meta:
        verbose_name = "অনুপস্থিতির আবেদন"
        verbose_name_plural = "শিক্ষার্থীদের অনুপস্থিতির আবেদন"
        ordering = ["-from_date", "-pk"]

    def __str__(self):
        return f"{self.student} - {self.reason}"

    def clean(self):
        if self.from_date and self.to_date:
            if self.to_date < self.from_date:
                raise ValidationError({"to_date": "শেষ তারিখ শুরুর আগে হতে পারে না।"})
            if (self.to_date - self.from_date).days > 60:
                raise ValidationError({"to_date": "একবারে ৬০ দিনের বেশি আবেদন করা যায় না। অফিসে কথা বলুন।"})
