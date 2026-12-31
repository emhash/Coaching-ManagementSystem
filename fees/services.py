from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum

from users.models import Student

from .models import Expense, Fee, Payment, TeacherPayment


def next_month(day):
    return day.replace(year=day.year + day.month // 12, month=day.month % 12 + 1, day=1)


@transaction.atomic
def make_monthly_fees(month, last_date):
    """Bill every regular student once for the month. Running it twice is safe.

    Returns (billed, students whose class has no monthly fee).
    """
    month = month.replace(day=1)
    billed = Fee.objects.filter(kind="monthly", month=month).values("student")
    students = Student.objects.active().filter(
        class_subjects__isnull=False, created_at__date__lt=next_month(month)
    ).exclude(pk__in=billed).select_related("class_subjects")
    fees, no_fee = [], 0
    for student in students:
        amount = student.class_subjects.monthly_fee
        if not amount:
            no_fee += 1
            continue
        discount = (amount * student.discount_percent / 100).quantize(Decimal(1), ROUND_HALF_UP)
        fees.append(Fee(student=student, kind="monthly", month=month, amount=amount, discount=discount, last_date=last_date))
    Fee.objects.bulk_create(fees)
    return len(fees), no_fee


def make_admission_fee(student, day):
    """Once per student, when the office approves the admission."""
    amount = student.class_subjects.admission_fee if student.class_subjects else 0
    if amount and not student.fees.filter(kind="admission").exists():
        return Fee.objects.create(student=student, kind="admission", month=day, amount=amount, last_date=day)
    return None


def month_summary(month):
    start, end = month.replace(day=1), next_month(month)

    def total(model, field):
        rows = model.objects.filter(**{f"{field}__gte": start, f"{field}__lt": end})
        return rows.aggregate(total=Sum("amount"))["total"] or Decimal(0)

    data = {
        "income": total(Payment, "paid_on"),
        "salary": total(TeacherPayment, "paid_on"),
        "expense": total(Expense, "spent_on"),
    }
    data["balance"] = data["income"] - data["salary"] - data["expense"]
    return data
