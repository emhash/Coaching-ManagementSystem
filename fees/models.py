from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import DecimalField, ExpressionWrapper, F, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর",
          "নভেম্বর", "ডিসেম্বর"]
MONEY = DecimalField(max_digits=12, decimal_places=2)
POSITIVE = [MinValueValidator(Decimal("0.01"))]
METHODS = [("cash", "নগদ টাকা"), ("bkash", "বিকাশ"), ("nagad", "নগদ (Nagad)"), ("rocket", "রকেট"), ("bank", "ব্যাংক")]


def month_label(day):
    return f"{MONTHS[day.month - 1]} {day.year}"


class FeeQuerySet(models.QuerySet):
    def with_totals(self):
        """Adds payable, paid and due to every row in one query."""
        paid = (
            Payment.objects.filter(fee=OuterRef("pk")).order_by().values("fee")
            .annotate(total=Sum("amount")).values("total")
        )
        return self.annotate(
            payable=ExpressionWrapper(F("amount") - F("discount"), output_field=MONEY),
            paid=Coalesce(Subquery(paid, output_field=MONEY), Decimal(0), output_field=MONEY),
        ).annotate(due=ExpressionWrapper(F("payable") - F("paid"), output_field=MONEY))

    def total_due(self):
        return self.with_totals().filter(due__gt=0).aggregate(total=Sum("due"))["total"] or Decimal(0)


class Fee(models.Model):
    KINDS = [("monthly", "মাসিক বেতন"), ("admission", "ভর্তি ফি"), ("exam", "পরীক্ষার ফি"), ("other", "অন্যান্য")]

    student = models.ForeignKey("users.Student", on_delete=models.PROTECT, related_name="fees", verbose_name="শিক্ষার্থী")
    kind = models.CharField("খাত", max_length=10, choices=KINDS, default="monthly")
    month = models.DateField("মাস", help_text="মাসের যেকোনো তারিখ দিন")
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    discount = models.DecimalField("ছাড়", max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    last_date = models.DateField("পরিশোধের শেষ তারিখ")

    objects = FeeQuerySet.as_manager()

    class Meta:
        verbose_name = "বেতন/ফি"
        verbose_name_plural = "বেতন ও ফি"
        ordering = ["-month", "student__s_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "month"], condition=models.Q(kind="monthly"), name="one_monthly_fee_per_month"
            )
        ]

    def __str__(self):
        return f"{self.get_kind_display()} – {month_label(self.month)}"

    def save(self, *args, **kwargs):
        self.month = self.month.replace(day=1)
        super().save(*args, **kwargs)

    def clean(self):
        if self.amount is not None and self.discount is not None and self.discount > self.amount:
            raise ValidationError({"discount": "ছাড় মূল টাকার চেয়ে বেশি হতে পারে না।"})
        if self.month and self.kind == "monthly" and self.student_id and Fee.objects.filter(
            student=self.student_id, kind="monthly", month=self.month.replace(day=1)
        ).exclude(pk=self.pk).exists():
            raise ValidationError({"month": "এই শিক্ষার্থীর এই মাসের বেতন আগেই ধরা হয়েছে।"})

    def balance(self, without=None):
        """Still to pay, read fresh from the database."""
        paid = self.payments.exclude(pk=without.pk if without else None).aggregate(total=Sum("amount"))["total"]
        return self.amount - self.discount - (paid or 0)

    @property
    def status(self):
        """(css class, label); needs a row from with_totals()"""
        if self.due <= 0:
            return "completed", "পরিশোধ"
        if self.last_date < timezone.localdate():
            return "late", "মেয়াদ শেষ"
        return "pending", "আংশিক" if self.paid else "বাকি"


class Payment(models.Model):
    fee = models.ForeignKey(Fee, on_delete=models.PROTECT, related_name="payments", verbose_name="ফি")
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField("মাধ্যম", max_length=10, choices=METHODS, default="cash")
    transaction_id = models.CharField("ট্রানজেকশন আইডি", max_length=60, blank=True)
    paid_on = models.DateField("তারিখ", default=timezone.localdate)

    class Meta:
        verbose_name = "আদায়"
        verbose_name_plural = "আদায়"
        ordering = ["-paid_on", "-pk"]

    def __str__(self):
        return self.receipt_no

    @property
    def receipt_no(self):
        return f"R{self.paid_on:%y%m}-{self.pk or 0:05d}"

    def clean(self):
        if self.method != "cash" and not self.transaction_id:
            raise ValidationError({"transaction_id": "ট্রানজেকশন আইডি লিখুন।"})
        if self.amount and self.fee_id and self.fee.pk and self.amount > self.fee.balance(without=self):
            raise ValidationError({"amount": f"বাকি আছে {self.fee.balance(without=self)} টাকা, এর বেশি নেওয়া যাবে না।"})


class TeacherPayment(models.Model):
    teacher = models.ForeignKey(
        "users.Teacher", on_delete=models.PROTECT, related_name="payments", verbose_name="শিক্ষক"
    )
    month = models.DateField("যে মাসের সম্মানী", help_text="মাসের যেকোনো তারিখ দিন")
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField("মাধ্যম", max_length=10, choices=METHODS, default="cash")
    paid_on = models.DateField("দেওয়ার তারিখ", default=timezone.localdate)

    class Meta:
        verbose_name = "শিক্ষকের সম্মানী"
        verbose_name_plural = "শিক্ষকদের সম্মানী"
        ordering = ["-paid_on", "-pk"]

    def __str__(self):
        return f"{self.teacher} – {month_label(self.month)}"


class Expense(models.Model):
    title = models.CharField("বিবরণ", max_length=150)
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    spent_on = models.DateField("তারিখ", default=timezone.localdate)

    class Meta:
        verbose_name = "খরচ"
        verbose_name_plural = "খরচ"
        ordering = ["-spent_on", "-pk"]

    def __str__(self):
        return self.title
