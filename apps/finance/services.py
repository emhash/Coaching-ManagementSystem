from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum

from apps.users.models import Student

from .models import Expense, Invoice, Payment, SalaryPayment


def first_of_month(day):
    return day.replace(day=1)


def shift_month(day, by):
    index = day.year * 12 + day.month - 1 + by
    return day.replace(year=index // 12, month=index % 12 + 1, day=1)


def discount_for(amount, percent):
    return (Decimal(amount) * percent / 100).quantize(Decimal("1"), ROUND_HALF_UP)


@transaction.atomic
def generate_monthly_invoices(month, due_date):
    """Bill every active student once for ``month``. Safe to run again: billed students are skipped.

    Returns (created, skipped_without_fee).
    """
    period = first_of_month(month)
    billed = Invoice.objects.filter(kind=Invoice.Kind.MONTHLY, period=period).values("student")
    students = (
        Student.objects.active()
        .filter(joined_on__lt=shift_month(period, 1), class_level__isnull=False)
        .exclude(pk__in=billed)
        .select_related("class_level")
    )
    invoices, no_fee = [], 0
    for student in students:
        fee = student.class_level.monthly_fee
        if not fee:
            no_fee += 1
            continue
        invoices.append(Invoice(
            student=student, kind=Invoice.Kind.MONTHLY, period=period, amount=fee, due_date=due_date,
            discount=discount_for(fee, student.discount_percent),
        ))
    Invoice.objects.bulk_create(invoices)
    return len(invoices), no_fee


def create_admission_invoice(student):
    """Called on approval. Does nothing without an admission fee or when already billed."""
    fee = student.class_level.admission_fee if student.class_level else 0
    if not fee or student.invoices.filter(kind=Invoice.Kind.ADMISSION).exists():
        return None
    return Invoice.objects.create(
        student=student, kind=Invoice.Kind.ADMISSION, period=first_of_month(student.joined_on),
        amount=fee, due_date=student.joined_on,
    )


class OverpaymentError(Exception):
    pass


@transaction.atomic
def record_payment(invoice, received_by, **fields):
    """The row lock stops two desks from collecting the same due twice."""
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if fields["amount"] > invoice.balance():
        raise OverpaymentError
    return Payment.objects.create(invoice=invoice, received_by=received_by, **fields)


def total_due(students=None):
    invoices = Invoice.objects.unpaid()
    if students is not None:
        invoices = invoices.filter(student__in=students)
    return invoices.aggregate(total=Sum("due"))["total"] or Decimal(0)


def month_summary(month):
    start, end = first_of_month(month), shift_month(month, 1)

    def total(queryset, field):
        rows = queryset.filter(**{f"{field}__gte": start, f"{field}__lt": end})
        return rows.aggregate(total=Sum("amount"))["total"] or Decimal(0)

    income = total(Payment.objects, "paid_on")
    salary = total(SalaryPayment.objects, "paid_on")
    expense = total(Expense.objects, "spent_on")
    return {
        "month": start, "income": income, "salary": salary, "expense": expense,
        "balance": income - salary - expense,
    }
