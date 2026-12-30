from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel
from apps.core.storage import private_storage
from apps.core.validators import validate_document

from .schedule import WEEKDAYS, as_day_set, slots_clash


class Subject(models.Model):
    name = models.CharField("বিষয়", max_length=100, unique=True)

    class Meta:
        verbose_name = "বিষয়"
        verbose_name_plural = "বিষয়"
        ordering = ["name"]

    def __str__(self):
        return self.name


class ClassLevel(models.Model):
    class Group(models.TextChoices):
        GENERAL = "general", "সাধারণ"
        SCIENCE = "science", "বিজ্ঞান"
        COMMERCE = "commerce", "ব্যবসায় শিক্ষা"
        ARTS = "arts", "মানবিক"

    name = models.CharField("শ্রেণি", max_length=50)
    group = models.CharField("বিভাগ", max_length=10, choices=Group.choices, default=Group.GENERAL)
    order = models.PositiveSmallIntegerField("ক্রম", default=0, help_text="ছোট সংখ্যা আগে দেখায়")
    subjects = models.ManyToManyField(Subject, blank=True, related_name="class_levels", verbose_name="বিষয়")
    monthly_fee = models.DecimalField("মাসিক বেতন", max_digits=8, decimal_places=2, default=0)
    admission_fee = models.DecimalField("ভর্তি ফি", max_digits=8, decimal_places=2, default=0)
    is_active = models.BooleanField("ভর্তি চলছে", default=True)

    class Meta:
        verbose_name = "শ্রেণি"
        verbose_name_plural = "শ্রেণি"
        ordering = ["order", "name", "group"]
        constraints = [models.UniqueConstraint(fields=["name", "group"], name="unique_class_and_group")]

    def __str__(self):
        return self.name if self.group == self.Group.GENERAL else f"{self.name} ({self.get_group_display()})"


class Shift(models.Model):
    name = models.CharField("শিফট", max_length=50, unique=True)

    class Meta:
        verbose_name = "শিফট"
        verbose_name_plural = "শিফট"
        ordering = ["pk"]

    def __str__(self):
        return self.name


class Batch(models.Model):
    name = models.CharField("ব্যাচ", max_length=50)
    shift = models.ForeignKey(Shift, on_delete=models.PROTECT, related_name="batches", verbose_name="শিফট")
    capacity = models.PositiveSmallIntegerField("মোট আসন", default=35)
    start_time = models.TimeField("শুরু", null=True, blank=True)
    end_time = models.TimeField("শেষ", null=True, blank=True)
    is_extra_care = models.BooleanField("এক্সট্রা ক্লাসের ব্যাচ", default=False)
    is_active = models.BooleanField("চালু", default=True)

    class Meta:
        verbose_name = "ব্যাচ"
        verbose_name_plural = "ব্যাচ"
        ordering = ["shift", "name"]

    def __str__(self):
        return f"{self.name} ({self.shift})"

    def active_students(self):
        return self.students.active()

    def seats_left(self, excluding=None):
        """Counted when asked, never stored, so it cannot go out of date."""
        students = self.active_students()
        if excluding is not None and excluding.pk:
            students = students.exclude(pk=excluding.pk)
        return self.capacity - students.count()


class RoutineSlot(models.Model):
    """One class in the weekly routine: who teaches what to whom, and when."""

    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name="slots", verbose_name="ব্যাচ")
    class_level = models.ForeignKey(ClassLevel, on_delete=models.CASCADE, related_name="slots", verbose_name="শ্রেণি")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="slots", verbose_name="বিষয়")
    teacher = models.ForeignKey(
        "users.Teacher", on_delete=models.SET_NULL, null=True, blank=True, related_name="slots", verbose_name="শিক্ষক"
    )
    days = models.JSONField("বার", default=list, blank=True, help_text="কোনো বার না দিলে প্রতিদিন ধরা হবে")
    start_time = models.TimeField("শুরু", null=True, blank=True)
    end_time = models.TimeField("শেষ", null=True, blank=True)
    room = models.CharField("রুম", max_length=30, blank=True)

    class Meta:
        verbose_name = "রুটিন"
        verbose_name_plural = "ক্লাস রুটিন"
        ordering = ["start_time", "batch"]

    def __str__(self):
        return f"{self.class_level} · {self.batch.name} · {self.subject}"

    @property
    def day_names(self):
        days = as_day_set(self.days)
        if len(days) == 7:
            return "প্রতিদিন"
        return ", ".join(label for number, label in WEEKDAYS if number in days)

    def runs_on(self, day):
        return day.weekday() in as_day_set(self.days)

    def clean(self):
        if not (self.start_time and self.end_time):
            return
        if self.start_time >= self.end_time:
            raise ValidationError({"end_time": "শেষ সময় শুরুর পরে হতে হবে।"})
        same_people = Q(batch=self.batch_id, class_level=self.class_level_id)
        if self.teacher_id:
            same_people |= Q(teacher=self.teacher_id)
        if self.room:
            same_people |= Q(room__iexact=self.room)
        others = RoutineSlot.objects.filter(
            same_people, start_time__isnull=False, end_time__isnull=False
        ).exclude(pk=self.pk).select_related("batch", "class_level", "subject", "teacher")
        for other in others:
            if not slots_clash(self, other):
                continue
            if other.teacher_id and other.teacher_id == self.teacher_id:
                who = f"{other.teacher} স্যার/ম্যাডামের"
            elif other.batch_id == self.batch_id and other.class_level_id == self.class_level_id:
                who = "এই ব্যাচের"
            else:
                who = f"{other.room} রুমে"
            raise ValidationError(
                f"এই সময়ে {who} আরেকটি ক্লাস আছে: {other} "
                f"({other.day_names}, {other.start_time:%H:%M}–{other.end_time:%H:%M})।"
            )


class TeachingMaterialQuerySet(models.QuerySet):
    def for_student(self, student):
        """Same class, a subject the student takes, and the student's batch (or every batch)."""
        return self.filter(
            Q(batch__isnull=True) | Q(batch=student.batch_id),
            class_level=student.class_level_id,
            subject__in=student.subjects.all(),
        ).select_related("subject", "teacher", "batch")

    def by_teacher(self, teacher):
        return self.filter(teacher=teacher).select_related("subject", "class_level", "batch")


class TeachingMaterial(TimeStampedModel):
    """Anything a teacher gives to a class: note, homework, quiz."""

    title = models.CharField("শিরোনাম", max_length=150)
    teacher = models.ForeignKey(
        "users.Teacher", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="শিক্ষক"
    )
    class_level = models.ForeignKey(ClassLevel, on_delete=models.CASCADE, verbose_name="শ্রেণি")
    batch = models.ForeignKey(
        Batch, on_delete=models.CASCADE, null=True, blank=True, verbose_name="ব্যাচ",
        help_text="খালি রাখলে এই শ্রেণির সব ব্যাচ পাবে",
    )
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, verbose_name="বিষয়")

    objects = TeachingMaterialQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class StudyNote(TeachingMaterial):
    file = models.FileField("ফাইল", upload_to="notes", storage=private_storage, validators=[validate_document])

    class Meta(TeachingMaterial.Meta):
        verbose_name = "শিট/নোট"
        verbose_name_plural = "শিট ও নোট"


class Homework(TeachingMaterial):
    details = models.TextField("বিস্তারিত")
    due_date = models.DateField("জমার শেষ তারিখ")

    class Meta(TeachingMaterial.Meta):
        verbose_name = "বাড়ির কাজ"
        verbose_name_plural = "বাড়ির কাজ"
        ordering = ["-due_date"]

    @property
    def is_open(self):
        return timezone.localdate() <= self.due_date


class HomeworkSubmission(TimeStampedModel):
    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey("users.Student", on_delete=models.CASCADE, related_name="submissions")
    text = models.TextField("উত্তর", blank=True)
    file = models.FileField(
        "ফাইল বা ছবি", upload_to="homework", storage=private_storage, blank=True, validators=[validate_document]
    )
    feedback = models.CharField("শিক্ষকের মন্তব্য", max_length=250, blank=True)
    is_checked = models.BooleanField("দেখা হয়েছে", default=False)

    class Meta:
        verbose_name = "জমা দেওয়া কাজ"
        verbose_name_plural = "জমা দেওয়া কাজ"
        ordering = ["student__name"]
        constraints = [models.UniqueConstraint(fields=["homework", "student"], name="one_submission_per_homework")]

    def __str__(self):
        return f"{self.student} – {self.homework}"
