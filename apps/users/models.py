import secrets
from datetime import date

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ObjectDoesNotExist
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel

from .managers import CustomUserManager


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "student", "শিক্ষার্থী"
        TEACHER = "teacher", "শিক্ষক"
        GUARDIAN = "guardian", "অভিভাবক"
        MANAGER = "manager", "পরিচালক"

    # Roles a visitor may pick on the public sign-up page. Never add MANAGER here.
    SELF_REGISTER_ROLES = (Role.STUDENT, Role.TEACHER, Role.GUARDIAN)

    username = None
    email = models.EmailField("ইমেইল", unique=True, max_length=354)
    phone_number = models.CharField("মোবাইল নম্বর", max_length=15, blank=True, null=True, db_index=True)
    role = models.CharField("ভূমিকা", max_length=10, choices=Role.choices)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["phone_number"]

    objects = CustomUserManager()

    class Meta:
        verbose_name = "অ্যাকাউন্ট"
        verbose_name_plural = "অ্যাকাউন্ট"

    def __str__(self):
        return f"{self.display_name} ({self.get_role_display()})"

    @property
    def is_manager(self):
        return self.is_superuser or self.role == self.Role.MANAGER

    @property
    def profile(self):
        """Student, Teacher or Guardian row; None for managers."""
        if self.role in self.SELF_REGISTER_ROLES:
            try:
                return getattr(self, self.role)
            except ObjectDoesNotExist:
                return None
        return None

    @property
    def is_approved(self):
        return self.is_manager or bool(self.profile and self.profile.is_approved)

    @property
    def display_name(self):
        profile = self.profile
        return (profile.name if profile else self.get_full_name()) or self.email


class Profile(TimeStampedModel):
    """What students, teachers and guardians have in common."""

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, verbose_name="অ্যাকাউন্ট")
    name = models.CharField("পূর্ণ নাম", max_length=170, blank=True)
    photo = models.ImageField("ছবি", upload_to="profiles", blank=True)
    profile_completed = models.BooleanField("প্রোফাইল পূর্ণ", default=False)
    is_approved = models.BooleanField("অনুমোদিত", default=False)

    class Meta:
        abstract = True

    def __str__(self):
        return self.name or self.user.email


class Teacher(Profile):
    class Background(models.TextChoices):
        SCIENCE = "science", "বিজ্ঞান"
        COMMERCE = "commerce", "ব্যবসায় শিক্ষা"
        ARTS = "arts", "মানবিক"

    background = models.CharField("বিভাগ", max_length=20, choices=Background.choices, default=Background.SCIENCE)
    qualification = models.CharField("শিক্ষাগত যোগ্যতা", max_length=200, blank=True)
    present_address = models.CharField("বর্তমান ঠিকানা", max_length=150, blank=True)
    permanent_address = models.CharField("স্থায়ী ঠিকানা", max_length=150, blank=True)
    extra_phone = models.CharField("অতিরিক্ত মোবাইল", max_length=50, blank=True)
    monthly_salary = models.DecimalField("মাসিক সম্মানী", max_digits=10, decimal_places=2, default=0)
    show_on_website = models.BooleanField("ওয়েবসাইটে দেখান", default=False)

    class Meta:
        verbose_name = "শিক্ষক"
        verbose_name_plural = "শিক্ষক"
        ordering = ["name"]


class StudentQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_approved=True, status=Student.Status.ACTIVE)

    def pending(self):
        return self.filter(is_approved=False, profile_completed=True, status=Student.Status.ACTIVE)

    def taught_by(self, teacher):
        """Students who take a subject this teacher teaches, in the same class and batch."""
        return self.active().filter(
            batch__slots__teacher=teacher,
            batch__slots__class_level=models.F("class_level"),
            batch__slots__subject=models.F("subjects"),
        ).distinct()


class Student(Profile):
    class Status(models.TextChoices):
        ACTIVE = "active", "নিয়মিত"
        LEFT = "left", "কোচিং ছেড়েছে"

    student_id = models.PositiveIntegerField("শিক্ষার্থী আইডি", unique=True, null=True, blank=True)
    status = models.CharField("অবস্থা", max_length=10, choices=Status.choices, default=Status.ACTIVE)
    joined_on = models.DateField("ভর্তির তারিখ", default=timezone.localdate)
    school_name = models.CharField("স্কুল/কলেজ", max_length=150, blank=True)
    phone = models.CharField("শিক্ষার্থীর মোবাইল", max_length=15, blank=True)

    class_level = models.ForeignKey(
        "academics.ClassLevel", on_delete=models.PROTECT, null=True, blank=True,
        related_name="students", verbose_name="শ্রেণি",
    )
    shift = models.ForeignKey(
        "academics.Shift", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="students", verbose_name="পছন্দের শিফট",
    )
    batch = models.ForeignKey(
        "academics.Batch", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="students", verbose_name="ব্যাচ",
    )
    subjects = models.ManyToManyField(
        "academics.Subject", blank=True, related_name="students", verbose_name="বিষয়"
    )

    guardian_phone = models.CharField("অভিভাবকের মোবাইল", max_length=15)
    guardian_email = models.EmailField("অভিভাবকের ইমেইল", max_length=100, blank=True)
    guardian_phone_verified = models.BooleanField("অভিভাবকের মোবাইল যাচাই হয়েছে", default=False)

    needs_extra_care = models.BooleanField(
        "এক্সট্রা ক্লাস দরকার", default=False, help_text="দুর্বল শিক্ষার্থীদের আলাদা ব্যাচ/এক্সট্রা ক্লাসের তালিকার জন্য"
    )
    discount_percent = models.PositiveSmallIntegerField(
        "বেতন ছাড় (%)", default=0, validators=[MaxValueValidator(100)],
        help_text="আর্থিকভাবে অসচ্ছল শিক্ষার্থীর জন্য। মাসিক বেতনে নিজে থেকেই বাদ যাবে।",
    )

    objects = StudentQuerySet.as_manager()

    class Meta:
        verbose_name = "শিক্ষার্থী"
        verbose_name_plural = "শিক্ষার্থী"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if self.student_id is None:
            self.student_id = self.new_student_id()
            if kwargs.get("update_fields"):
                kwargs["update_fields"] = {*kwargs["update_fields"], "student_id"}
        super().save(*args, **kwargs)

    @classmethod
    def new_student_id(cls):
        """Year + 4 random digits, e.g. 264831: readable, and does not reveal the student count."""
        prefix = date.today().year % 100 * 10_000
        while True:
            candidate = prefix + secrets.randbelow(10_000)
            if not cls.objects.filter(student_id=candidate).exists():
                return candidate


class Guardian(Profile):
    children = models.ManyToManyField(Student, blank=True, related_name="guardians", verbose_name="সন্তান")
    present_address = models.CharField("ঠিকানা", max_length=150, blank=True)
    extra_phone = models.CharField("অতিরিক্ত মোবাইল", max_length=50, blank=True)

    class Meta:
        verbose_name = "অভিভাবক"
        verbose_name_plural = "অভিভাবক"
        ordering = ["name"]
