from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel
from apps.core.storage import private_storage
from apps.core.validators import validate_document


class NoticeQuerySet(models.QuerySet):
    def current(self):
        return self.filter(Q(expires_on__isnull=True) | Q(expires_on__gte=timezone.localdate()))

    def visible_to(self, user):
        """Current notices for this person, their batch or their role."""
        notices = self.current().select_related("batch", "student", "created_by")
        if user.is_manager:
            return notices
        A = Notice.Audience
        everyone = Q(audience=A.ALL)
        if user.role == "teacher":
            return notices.filter(everyone | Q(audience=A.TEACHERS) | Q(created_by=user))
        if user.role == "student":
            students = [user.student]
            own_group = Q(audience=A.STUDENTS)
        elif user.role == "guardian":
            students = list(user.guardian.children.all())
            own_group = Q(audience=A.GUARDIANS)
        else:
            return notices.none()
        batches = [s.batch_id for s in students if s.batch_id]
        return notices.filter(
            everyone | own_group | Q(audience=A.BATCH, batch__in=batches) | Q(audience=A.STUDENT, student__in=students)
        )


class Notice(TimeStampedModel):
    class Audience(models.TextChoices):
        ALL = "all", "সবাই"
        STUDENTS = "students", "সব শিক্ষার্থী"
        GUARDIANS = "guardians", "সব অভিভাবক"
        TEACHERS = "teachers", "সব শিক্ষক"
        BATCH = "batch", "একটি ব্যাচ"
        STUDENT = "student", "একজন শিক্ষার্থী"

    title = models.CharField("শিরোনাম", max_length=250)
    body = models.TextField("বিস্তারিত", blank=True)
    audience = models.CharField("কার জন্য", max_length=10, choices=Audience.choices, default=Audience.ALL)
    batch = models.ForeignKey(
        "academics.Batch", on_delete=models.CASCADE, null=True, blank=True, verbose_name="ব্যাচ"
    )
    student = models.ForeignKey(
        "users.Student", on_delete=models.CASCADE, null=True, blank=True, verbose_name="শিক্ষার্থী"
    )
    expires_on = models.DateField("যত দিন দেখাবে", null=True, blank=True)
    show_on_website = models.BooleanField("ওয়েবসাইটেও দেখান", default=False)
    created_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, related_name="+")

    objects = NoticeQuerySet.as_manager()

    class Meta:
        verbose_name = "নোটিশ"
        verbose_name_plural = "নোটিশ"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def audience_label(self):
        target = {self.Audience.BATCH: self.batch, self.Audience.STUDENT: self.student}.get(self.audience)
        return str(target) if target else self.get_audience_display()


class Message(TimeStampedModel):
    sender = models.ForeignKey(
        "users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="sent_messages",
        verbose_name="প্রেরক",
    )
    recipient = models.ForeignKey(
        "users.CustomUser", on_delete=models.CASCADE, related_name="received_messages", verbose_name="প্রাপক"
    )
    subject = models.CharField("বিষয়", max_length=250)
    body = models.TextField("বার্তা", blank=True)
    read_at = models.DateTimeField("পড়া হয়েছে", null=True, blank=True)

    class Meta:
        verbose_name = "বার্তা"
        verbose_name_plural = "বার্তা"
        ordering = ["-created_at"]

    def __str__(self):
        return self.subject


class LeaveApplication(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "অপেক্ষমাণ"
        APPROVED = "approved", "মঞ্জুর"
        REJECTED = "rejected", "নামঞ্জুর"

    teacher = models.ForeignKey(
        "users.Teacher", on_delete=models.CASCADE, related_name="leaves", verbose_name="শিক্ষক"
    )
    reason = models.CharField("কারণ", max_length=250)
    details = models.TextField("বিস্তারিত", blank=True)
    start_date = models.DateField("শুরু", null=True)
    end_date = models.DateField("শেষ", null=True)
    attachment = models.FileField(
        "কাগজপত্র", upload_to="leave", storage=private_storage, blank=True, validators=[validate_document]
    )
    status = models.CharField("অবস্থা", max_length=10, choices=Status.choices, default=Status.PENDING)

    class Meta:
        verbose_name = "ছুটির আবেদন"
        verbose_name_plural = "ছুটির আবেদন"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.teacher}: {self.reason}"

    @property
    def badge(self):
        tone = {"pending": "wait", "approved": "good", "rejected": "bad"}[self.status]
        return tone, self.get_status_display()


class Feedback(TimeStampedModel):
    student = models.OneToOneField(
        "users.Student", on_delete=models.CASCADE, related_name="feedback", verbose_name="শিক্ষার্থী"
    )
    rating = models.PositiveSmallIntegerField(
        "রেটিং", default=5, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField("মতামত", blank=True)
    may_publish = models.BooleanField("ওয়েবসাইটে আমার নামসহ দেখানো যাবে", default=False)
    is_published = models.BooleanField("ওয়েবসাইটে দেখান", default=False)

    class Meta:
        verbose_name = "মতামত"
        verbose_name_plural = "মতামত"
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.student}: {self.rating}/5"
