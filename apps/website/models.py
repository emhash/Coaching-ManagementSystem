from datetime import timedelta

from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SingletonModel, TimeStampedModel


class SiteSettings(SingletonModel):
    """Everything on the public site that belongs to one client. Nothing is hard-coded in templates."""

    name = models.CharField("প্রতিষ্ঠানের নাম", max_length=120, default="কোচিং সেন্টার")
    short_name = models.CharField("সংক্ষিপ্ত নাম", max_length=30, default="কোচিং")
    logo = models.ImageField("লোগো", upload_to="site", blank=True)
    headline = models.CharField("প্রথম পাতার শিরোনাম", max_length=160, default="পড়াশোনা হোক নিয়মিত")
    intro = models.TextField("পরিচিতি", blank=True)
    phone = models.CharField("মোবাইল", max_length=20, blank=True)
    whatsapp = models.CharField("হোয়াটসঅ্যাপ", max_length=20, blank=True)
    email = models.EmailField("ইমেইল", blank=True)
    address = models.CharField("ঠিকানা", max_length=250, blank=True)
    office_hours = models.CharField("অফিস সময়", max_length=120, blank=True)
    facebook_url = models.URLField("ফেসবুক পেজ", blank=True)
    map_url = models.URLField("ম্যাপের লিংক", max_length=500, blank=True)
    trial_days = models.PositiveSmallIntegerField("ফ্রি ক্লাস (দিন)", default=0, help_text="০ দিলে দেখাবে না")
    show_fees = models.BooleanField("ওয়েবসাইটে বেতন দেখান", default=False)

    class Meta:
        verbose_name = "ওয়েবসাইটের তথ্য"
        verbose_name_plural = "ওয়েবসাইটের তথ্য"

    def __str__(self):
        return self.name


class Service(models.Model):
    title = models.CharField("সুবিধা", max_length=120)
    description = models.CharField("বিবরণ", max_length=300, blank=True)
    order = models.PositiveSmallIntegerField("ক্রম", default=0)

    class Meta:
        verbose_name = "সুবিধা"
        verbose_name_plural = "সুবিধাসমূহ"
        ordering = ["order", "pk"]

    def __str__(self):
        return self.title


class Post(TimeStampedModel):
    title = models.CharField("শিরোনাম", max_length=160)
    slug = models.SlugField("লিংক", max_length=160, unique=True, allow_unicode=True)
    cover = models.ImageField("ছবি", upload_to="posts", blank=True)
    summary = models.CharField("সারাংশ", max_length=250, blank=True)
    body = models.TextField("লেখা")
    published_on = models.DateField("তারিখ", default=timezone.localdate)
    is_published = models.BooleanField("প্রকাশিত", default=True)

    class Meta:
        verbose_name = "খবর"
        verbose_name_plural = "খবর ও আয়োজন"
        ordering = ["-published_on", "-pk"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("website:post", args=[self.slug])


class Enquiry(TimeStampedModel):
    class Status(models.TextChoices):
        NEW = "new", "নতুন"
        CONTACTED = "contacted", "কথা হয়েছে"
        TRIAL = "trial", "ফ্রি ক্লাস চলছে"
        ADMITTED = "admitted", "ভর্তি হয়েছে"
        CLOSED = "closed", "আগ্রহী নয়"

    name = models.CharField("শিক্ষার্থীর নাম", max_length=120)
    phone = models.CharField("মোবাইল", max_length=15)
    class_level = models.ForeignKey(
        "academics.ClassLevel", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="শ্রেণি"
    )
    message = models.TextField("কিছু বলতে চান?", blank=True, max_length=1000)
    status = models.CharField("অবস্থা", max_length=10, choices=Status.choices, default=Status.NEW)
    trial_start = models.DateField("ফ্রি ক্লাস শুরু", null=True, blank=True)
    note = models.TextField("অফিসের নোট", blank=True)

    class Meta:
        verbose_name = "ভর্তির আগ্রহ"
        verbose_name_plural = "ভর্তির আগ্রহ"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.phone})"

    @property
    def trial_end(self):
        """Last free day; the first class counts as day one."""
        days = SiteSettings.load().trial_days
        return self.trial_start + timedelta(days=days - 1) if self.trial_start and days else None

    @property
    def badge(self):
        tone = {"new": "bad", "contacted": "wait", "trial": "wait", "admitted": "good"}.get(self.status, "plain")
        return tone, self.get_status_display()
