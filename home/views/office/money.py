"""Fees, payments, salaries and expenses."""
from datetime import timedelta

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.exports import csv_response
from core.sms import send_sms, sms_enabled
from core.templatetags.ui import money
from core.text import to_bn_digits
from fees.models import Expense, Fee, Payment, TeacherPayment
from fees.services import make_monthly_fees, month_summary, next_month
from users.models import ClassWithSubject, Student
from website.models import SiteInfo

from ...forms import ClassFeeForm, ExpenseForm, MonthlyFeeForm, PaymentForm, SalaryForm
from ..teacher import read_month
from .tools import chosen, delete_row, need, pages, staff_required


def due_text(fee, site):
    return (f"সম্মানিত অভিভাবক, {fee.student} এর {to_bn_digits(fee)} বাবদ {money(fee.due)} বাকি আছে। "
            f"শেষ তারিখ {to_bn_digits(f'{fee.last_date:%d/%m/%Y}')}। {site.name}, {site.phone}")


def fee_page(request):
    today = timezone.localdate()
    monthly = MonthlyFeeForm(initial={'month': today, 'last_date': max(today, today.replace(day=10))}, prefix='m')
    extra = ClassFeeForm(initial={'month': today, 'last_date': today + timedelta(days=7)}, prefix='c')
    level, state, text = chosen(request, 'level', ClassWithSubject.objects.all()), request.GET.get('state', 'due'), \
        request.GET.get('q', '').strip()
    rows = Fee.objects.with_totals().select_related('student__class_subjects')
    if state != 'all':
        rows = rows.filter(due__gt=0)
    if state == 'late':
        rows = rows.filter(last_date__lt=today)
    if request.GET.get('month'):
        rows = rows.filter(month=read_month(request.GET['month']))
    if level:
        rows = rows.filter(student__class_subjects=level)
    if text:
        match = Q(student__s_name__icontains=text) | Q(student__guardian_phone__contains=text)
        rows = rows.filter(match | Q(student__s_id=int(text)) if text.isdecimal() and len(text) < 10 else match)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'sms' and sms_enabled():
            need(request, 'fees.change_fee')
            site = SiteInfo.load()
            sent = sum(send_sms(fee.student.guardian_phone, due_text(fee, site)) for fee in rows.filter(due__gt=0))
            messages.success(request, f"{to_bn_digits(sent)}টি SMS পাঠানো হয়েছে।")
            return redirect(request.get_full_path())
        need(request, 'fees.add_fee')
        if action == 'monthly':
            monthly = MonthlyFeeForm(request.POST, prefix='m')
            if monthly.is_valid():
                made, no_fee = make_monthly_fees(**monthly.cleaned_data)
                messages.success(request, f"{to_bn_digits(made)} জনের বেতন ধরা হয়েছে। আগে ধরা থাকলে আবার ধরা হয়নি।")
                if no_fee:
                    messages.warning(request, f"{to_bn_digits(no_fee)} জনের শ্রেণীতে মাসিক বেতন লেখা নেই, তাই বাদ গেছে।")
                return redirect(request.path)
        else:
            extra = ClassFeeForm(request.POST, prefix='c')
            if extra.is_valid():
                messages.success(request, f"{to_bn_digits(extra.save())} জনের ফি ধরা হয়েছে।")
                return redirect(request.path)

    if 'csv' in request.GET:
        return csv_response('fees', ['আইডি', 'নাম', 'শ্রেণী', 'ফি', 'মোট', 'দেওয়া', 'বাকি', 'শেষ তারিখ', 'মোবাইল'], (
            (f.student.s_id, f.student, f.student.class_subjects, f, f.payable, f.paid, f.due, f.last_date,
             f.student.guardian_phone) for f in rows
        ))
    site, page = SiteInfo.load(), pages(request, rows)
    for fee in page:
        fee.reminder = due_text(fee, site)
    return render(request, 'office/fees.html', {
        'page': page, 'monthly': monthly, 'extra': extra, 'level': level, 'state': state, 'q': text,
        'levels': ClassWithSubject.objects.filter(student__isnull=False).distinct(), 'sms': sms_enabled(),
        'total_due': Fee.objects.total_due(), 'month_money': month_summary(today),
        'late_count': Fee.objects.with_totals().filter(due__gt=0, last_date__lt=today).count(),
    })


@staff_required('fees.add_payment')
def collect(request, pk):
    """Take money for one fee, then show the receipt."""
    fee = get_object_or_404(Fee.objects.with_totals().select_related('student__class_subjects'), pk=pk)
    form = PaymentForm(request.POST or None, instance=Payment(fee=fee), initial={'amount': fee.due})
    if form.is_valid():
        payment = form.save()
        messages.success(request, f"{money(payment.amount)} জমা হয়েছে।")
        return redirect('receipt', payment.pk)
    return render(request, 'office/collect.html', {'fee': fee, 'form': form})


def accounts_page(request):
    month = read_month(request.GET.get('month'))
    forms = {'expense': ExpenseForm(prefix='e'), 'salary': SalaryForm(prefix='s', initial={'month': month})}
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'delete_expense':
            return delete_row(request, Expense, 'fees.delete_expense', "খরচটি মুছে ফেলা হয়েছে।")
        kind = 'salary' if action == 'salary' else 'expense'
        need(request, 'fees.add_teacherpayment' if kind == 'salary' else 'fees.add_expense')
        forms[kind] = (SalaryForm if kind == 'salary' else ExpenseForm)(request.POST, prefix=kind[0])
        if forms[kind].is_valid():
            forms[kind].save()
            messages.success(request, "হিসাব সেভ হয়েছে।")
            return redirect(request.get_full_path())
    this_month = {'gte': month, 'lt': next_month(month)}
    history, day = [], month
    for _ in range(6):
        history.insert(0, (day, month_summary(day)))
        day = (day - timedelta(days=1)).replace(day=1)
    return render(request, 'office/accounts.html', {
        'month': month, 'money': history[-1][1], 'forms': forms, 'history': history,
        'top': max([row['income'] for _, row in history] + [1]),
        'payments': Payment.objects.filter(**{f'paid_on__{k}': v for k, v in this_month.items()})
        .select_related('fee__student')[:50],
        'salaries': TeacherPayment.objects.filter(**{f'paid_on__{k}': v for k, v in this_month.items()})
        .select_related('teacher'),
        'expenses': Expense.objects.filter(**{f'spent_on__{k}': v for k, v in this_month.items()}),
        'student_count': Student.objects.active().count(),
    })
