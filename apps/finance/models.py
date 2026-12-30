from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import DecimalField, ExpressionWrapper, F, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core.models import TimeStampedModel

MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর",
          "নভেম্বর", "ডিসেম্বর"]
_MONEY = DecimalField(max_digits=12, decimal_places=2)
POSITIVE = [MinValueValidator(Decimal("0.01"))]


def month_label(day):
    return f"{MONTHS[day.month - 1]} {day.year}"


class PaymentMethod(models.TextChoices):
    CASH = "cash", "নগদ টাকা"
    BKASH = "bkash", "বিকাশ"
    NAGAD = "nagad", "নগদ (Nagad)"
    ROCKET = "rocket", "রকেট"
    BANK = "bank", "ব্যাংক"


class InvoiceQuerySet(models.QuerySet):
    def with_totals(self):
        """Adds paid, payable and due in one query."""
        paid = (
            Payment.objects.filter(invoice=OuterRef("pk")).order_by().values("invoice")
            .annotate(total=Sum("amount")).values("total")
        )
        return self.annotate(
            paid=Coalesce(Subquery(paid, output_field=_MONEY), Decimal(0), output_field=_MONEY),
            payable=ExpressionWrapper(F("amount") - F("discount"), output_field=_MONEY),
        ).annotate(due=ExpressionWrapper(F("payable") - F("paid"), output_field=_MONEY))

    def unpaid(self):
        return self.with_totals().filter(due__gt=0)


class Invoice(TimeStampedModel):
    class Kind(models.TextChoices):
        MONTHLY = "monthly", "মাসিক বেতন"
        ADMISSION = "admission", "ভর্তি ফি"
        EXAM = "exam", "পরীক্ষার ফি"
        OTHER = "other", "অন্যান্য"

    student = models.ForeignKey(
        "users.Student", on_delete=models.PROTECT, related_name="invoices", verbose_name="শিক্ষার্থী"
    )
    kind = models.CharField("খাত", max_length=10, choices=Kind.choices, default=Kind.MONTHLY)
    period = models.DateField("মাস", help_text="মাসের যেকোনো তারিখ দিন")
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    discount = models.DecimalField(
        "ছাড়", max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    due_date = models.DateField("পরিশোধের শেষ তারিখ")
    note = models.CharField("নোট", max_length=200, blank=True)

    objects = InvoiceQuerySet.as_manager()

    class Meta:
        verbose_name = "বেতন/ফি"
        verbose_name_plural = "বেতন ও ফি"
        ordering = ["-period", "student__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "period"], condition=models.Q(kind="monthly"), name="one_monthly_fee_per_month",
                violation_error_message="এই শিক্ষার্থীর এই মাসের বেতন আগেই ধরা হয়েছে।",
            ),
            models.CheckConstraint(
                condition=models.Q(discount__lte=F("amount")), name="discount_not_above_amount",
                violation_error_message="ছাড় মূল টাকার চেয়ে বেশি হতে পারে না।",
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} – {month_label(self.period)}"

    def balance(self):
        """Fresh amount still to be paid."""
        paid = self.payments.aggregate(total=Sum("amount"))["total"] or 0
        return self.amount - self.discount - paid

    @property
    def status(self):
        """(tone, label) for badges. Needs a row from ``with_totals()``."""
        if self.due <= 0:
            return "good", "পরিশোধ"
        if self.due_date < timezone.localdate():
            return "bad", "মেয়াদ শেষ"
        return ("wait", "আংশিক") if self.paid else ("wait", "বাকি")


class Payment(TimeStampedModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments", verbose_name="ফি")
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField("মাধ্যম", max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    reference = models.CharField("ট্রানজেকশন আইডি", max_length=60, blank=True)
    paid_on = models.DateField("তারিখ", default=timezone.localdate)
    received_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        verbose_name = "আদায়"
        verbose_name_plural = "আদায়"
        ordering = ["-paid_on", "-pk"]

    def __str__(self):
        return f"{self.receipt_no}: {self.amount}"

    @property
    def receipt_no(self):
        return f"R{self.paid_on:%y%m}-{self.pk:05d}"


class Expense(TimeStampedModel):
    class Category(models.TextChoices):
        RENT = "rent", "ভাড়া"
        UTILITY = "utility", "বিদ্যুৎ/ইন্টারনেট"
        PRINT = "print", "শিট ও প্রিন্ট"
        EVENT = "event", "ট্যুর ও অনুষ্ঠান"
        OTHER = "other", "অন্যান্য"

    title = models.CharField("বিবরণ", max_length=150)
    category = models.CharField("খাত", max_length=10, choices=Category.choices, default=Category.OTHER)
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    spent_on = models.DateField("তারিখ", default=timezone.localdate)

    class Meta:
        verbose_name = "খরচ"
        verbose_name_plural = "খরচ"
        ordering = ["-spent_on", "-pk"]

    def __str__(self):
        return self.title


class SalaryPayment(TimeStampedModel):
    teacher = models.ForeignKey(
        "users.Teacher", on_delete=models.PROTECT, related_name="salary_payments", verbose_name="শিক্ষক"
    )
    period = models.DateField("যে মাসের সম্মানী", help_text="মাসের যেকোনো তারিখ দিন")
    amount = models.DecimalField("টাকা", max_digits=10, decimal_places=2, validators=POSITIVE)
    method = models.CharField("মাধ্যম", max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    paid_on = models.DateField("দেওয়ার তারিখ", default=timezone.localdate)
    note = models.CharField("নোট", max_length=200, blank=True)

    class Meta:
        verbose_name = "শিক্ষকের সম্মানী"
        verbose_name_plural = "শিক্ষকদের সম্মানী"
        ordering = ["-period", "teacher__name"]

    def __str__(self):
        return f"{self.teacher} – {month_label(self.period)}"
