from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.validators import clean_bd_phone


class SiteInfo(models.Model):
    """Everything on the website that belongs to one coaching center. Only one row is used."""

    name = models.CharField("প্রতিষ্ঠানের নাম", max_length=120, default="কোচিং সেন্টার")
    short_name = models.CharField("সংক্ষিপ্ত নাম", max_length=40, default="কোচিং", help_text="মেনুর উপরে দেখাবে")
    headline = models.CharField("প্রথম পাতার শিরোনাম", max_length=160, default="বাচ্চা আপনার, দায়িত্ব আমাদের।")
    intro = models.TextField("পরিচিতি", blank=True)
    phone = models.CharField("মোবাইল", max_length=20, blank=True)
    whatsapp = models.CharField("হোয়াটসঅ্যাপ", max_length=20, blank=True)
    email = models.EmailField("ইমেইল", blank=True)
    address = models.CharField("ঠিকানা", max_length=250, blank=True)
    facebook = models.URLField("ফেসবুক", blank=True)
    youtube = models.URLField("ইউটিউব", blank=True)
    office_hours = models.CharField("অফিসের সময়", max_length=120, blank=True, help_text="যেমন: শনি থেকে বৃহস্পতি, বিকাল ৩টা থেকে রাত ৯টা")
    map_url = models.URLField("গুগল ম্যাপের লিংক", max_length=500, blank=True)
    free_class_days = models.PositiveSmallIntegerField("ফ্রি ক্লাস (দিন)", default=0, help_text="০ দিলে দেখাবে না")
    show_numbers = models.BooleanField("শিক্ষার্থী, শিক্ষক ও বিষয়ের সংখ্যা দেখান", default=True)
    show_fees = models.BooleanField("ওয়েবসাইটে বেতন দেখান", default=False)
    show_batches = models.BooleanField("ওয়েবসাইটে ব্যাচের সময় ও খালি আসন দেখান", default=True)

    class Meta:
        verbose_name = "ওয়েবসাইটের তথ্য"
        verbose_name_plural = "ওয়েবসাইটের তথ্য"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]


class Category(models.Model):
    """The boxes of the "ক্যাটাগরি" section."""

    title = models.CharField("শিরোনাম", max_length=120)
    text = models.TextField("বিবরণ", max_length=400)
    icon = models.CharField("আইকন", max_length=40, default="fas fa-graduation-cap", help_text="Font Awesome 5 এর নাম")
    order = models.PositiveSmallIntegerField("ক্রম", default=0)

    class Meta:
        verbose_name = "ক্যাটাগরি"
        verbose_name_plural = "প্রথম পাতার ক্যাটাগরি"
        ordering = ["order", "pk"]

    def __str__(self):
        return self.title


class OrderedModel(models.Model):
    """Small website lists that the office arranges by number."""

    order = models.PositiveSmallIntegerField("ক্রম", default=0)

    class Meta:
        abstract = True
        ordering = ["order", "pk"]


class Faq(OrderedModel):
    question = models.CharField("প্রশ্ন", max_length=200)
    answer = models.TextField("উত্তর", max_length=1000)

    class Meta(OrderedModel.Meta):
        verbose_name = "সাধারণ প্রশ্ন"
        verbose_name_plural = "সাধারণ প্রশ্ন ও উত্তর"

    def __str__(self):
        return self.question


class Achievement(OrderedModel):
    """Good results. The section stays hidden until the first one is added."""

    name = models.CharField("শিক্ষার্থীর নাম", max_length=120)
    result = models.CharField("অর্জন", max_length=160, help_text="যেমন: এসএসসি ২০২৬, জিপিএ ৫")
    image = models.ImageField("ছবি", upload_to="achievement", blank=True, help_text="শিক্ষার্থী ও অভিভাবকের অনুমতি নিয়ে দিন")

    class Meta(OrderedModel.Meta):
        verbose_name = "কৃতী শিক্ষার্থী"
        verbose_name_plural = "কৃতী শিক্ষার্থী"

    def __str__(self):
        return self.name


class GalleryPhoto(OrderedModel):
    image = models.ImageField("ছবি", upload_to="gallery")
    caption = models.CharField("ছবির কথা", max_length=160)

    class Meta(OrderedModel.Meta):
        verbose_name = "গ্যালারির ছবি"
        verbose_name_plural = "গ্যালারি"

    def __str__(self):
        return self.caption


class SampleQuestion(OrderedModel):
    """The small "test yourself" quiz on the first page."""

    question = models.CharField("প্রশ্ন", max_length=250)
    option_1 = models.CharField("উত্তর ১", max_length=120)
    option_2 = models.CharField("উত্তর ২", max_length=120)
    option_3 = models.CharField("উত্তর ৩", max_length=120, blank=True)
    option_4 = models.CharField("উত্তর ৪", max_length=120, blank=True)
    correct = models.PositiveSmallIntegerField("সঠিক উত্তর", choices=[(n, f"উত্তর {n}") for n in (1, 2, 3, 4)], default=1)

    class Meta(OrderedModel.Meta):
        verbose_name = "নমুনা MCQ"
        verbose_name_plural = "ওয়েবসাইটের নমুনা MCQ"

    def __str__(self):
        return self.question

    def clean(self):
        if self.correct and not getattr(self, f"option_{self.correct}"):
            raise ValidationError({"correct": "যে উত্তরটি সঠিক বলেছেন সেই ঘরটি খালি।"})

    @property
    def options(self):
        """[(text, is it the right one)]"""
        texts = [(n, getattr(self, f"option_{n}")) for n in (1, 2, 3, 4)]
        return [(text, n == self.correct) for n, text in texts if text]


class AnnouncementQuerySet(models.QuerySet):
    def showing(self, *audiences):
        """Notices running today for any of these audiences."""
        today = timezone.localdate()
        return self.filter(
            models.Q(last_date__isnull=True) | models.Q(last_date__gte=today), date__lte=today, audience__in=audiences
        )


class Announcement(models.Model):
    """The office notice board. Teachers write to their own batches with NoticeForStudent."""

    AUDIENCES = [("public", "সবাই (ওয়েবসাইটেও)"), ("student", "শিক্ষার্থী ও অভিভাবক"), ("teacher", "শিক্ষক")]

    title = models.CharField("শিরোনাম", max_length=160)
    body = models.TextField("বিস্তারিত", max_length=2000, blank=True)
    audience = models.CharField("কারা দেখবে", max_length=10, choices=AUDIENCES, default="student")
    date = models.DateField("যেদিন থেকে দেখাবে", default=timezone.localdate)
    last_date = models.DateField("যেদিন পর্যন্ত দেখাবে", null=True, blank=True)
    is_pinned = models.BooleanField("সবার উপরে রাখুন", default=False)

    objects = AnnouncementQuerySet.as_manager()

    class Meta:
        verbose_name = "অফিসের নোটিশ"
        verbose_name_plural = "অফিসের নোটিশ বোর্ড"
        ordering = ["-is_pinned", "-date", "-pk"]

    def __str__(self):
        return self.title

    def clean(self):
        if self.date and self.last_date and self.last_date < self.date:
            raise ValidationError({"last_date": "শেষ তারিখ শুরুর আগে হতে পারে না।"})


class Blog(models.Model):
    title = models.CharField("শিরোনাম", max_length=160)
    summary = models.CharField("সারাংশ", max_length=250, blank=True)
    body = models.TextField("লেখা")
    image = models.ImageField("ছবি", upload_to="blog", blank=True)
    date = models.DateField("তারিখ", default=timezone.localdate)
    is_published = models.BooleanField("প্রকাশিত", default=True)

    class Meta:
        verbose_name = "ব্লগ"
        verbose_name_plural = "ব্লগ ও ট্যুর"
        ordering = ["-date", "-pk"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog_detail", args=[self.pk])


class ContactMessage(models.Model):
    """Sent from the contact form: a question or an admission enquiry."""

    STATUS_CHOICES = [
        ("new", "নতুন"), ("called", "কথা হয়েছে"), ("trial", "ফ্রি ক্লাস চলছে"), ("admitted", "ভর্তি হয়েছে"),
        ("closed", "আগ্রহী নয়"),
    ]

    name = models.CharField("নাম", max_length=120)
    phone = models.CharField("মোবাইল নং", max_length=20, validators=[clean_bd_phone])
    email = models.EmailField("ইমেইল", blank=True)
    subject = models.CharField("যে বিষয়ে বলবেন", max_length=150, blank=True)
    message = models.TextField("আপনার কথা", max_length=1000, blank=True)
    status = models.CharField("অবস্থা", max_length=10, choices=STATUS_CHOICES, default="new")
    free_class_from = models.DateField("ফ্রি ক্লাস শুরু", null=True, blank=True)
    created_at = models.DateTimeField("এসেছে", auto_now_add=True)

    class Meta:
        verbose_name = "ওয়েবসাইটের বার্তা"
        verbose_name_plural = "ওয়েবসাইটের বার্তা ও ভর্তির আগ্রহ"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.phone})"

    @property
    def free_class_ends(self):
        days = SiteInfo.load().free_class_days
        return self.free_class_from + timedelta(days=days - 1) if self.free_class_from and days else None
