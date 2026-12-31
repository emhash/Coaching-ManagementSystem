"""Admission, approval and the lists of people."""
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from attendance.models import AbsenceNote, Attendance
from core.exports import csv_response
from fees.models import Fee
from fees.services import make_admission_fee, month_summary
from users.models import Batch, ClassWithSubject, Guardian, MakeBatch, Student, Teacher
from website.models import ContactMessage

from ...context_processors import badges
from ...forms import AdmitForm, StudentOfficeForm
from ...services import NO_EMAIL, admit_student, progress_of, reset_password
from .tools import chosen, need, pages, staff_required

APPROVAL_FIELDS = {'student': (Student, 's_approval'), 'teacher': (Teacher, 't_approval'), 'guardian': (Guardian, 'g_approval')}


def home_page(request):
    today = timezone.localdate()
    user = request.user
    may_see_money = user.has_perm('fees.view_fee') and user.has_perm('fees.view_expense')
    slots = MakeBatch.objects.select_related('batch__shift', 'class_name', 'subject', 'teacher')
    return render(request, 'office/home.html', {
        'today': today,
        'counts': badges(user),
        'student_count': Student.objects.active().count(),
        'teacher_count': Teacher.objects.filter(t_approval=True).count(),
        'attendance': Attendance.objects.filter(date=today).summary(),
        'absence_count': AbsenceNote.objects.on(today).count(),
        'money': month_summary(today) if may_see_money else None,
        'due': Fee.objects.total_due() if may_see_money else None,
        'classes': [c for c in slots if c.runs_on(today)],
        'enquiries': ContactMessage.objects.filter(status__in=('new', 'trial'))[:5],
        'batches': [(b, b.seats_left()) for b in Batch.objects.select_related('shift')],
    })


# ------------------------------- Approval -------------------------------
def approval_page(request):
    if request.method == 'POST':
        kind = request.POST.get('kind')
        if kind not in APPROVAL_FIELDS:
            raise Http404
        need(request, f'users.change_{kind}')
        model, field = APPROVAL_FIELDS[kind]
        person = get_object_or_404(model.objects.waiting(), pk=request.POST.get('id'))
        if request.POST.get('action') == 'refuse':
            person.user.is_active = False
            person.user.save(update_fields=['is_active'])
            messages.success(request, f"{person} এর আবেদন বাতিল করা হয়েছে।")
        else:
            approve(request, person, kind, field)
        return redirect(request.path)
    return render(request, 'office/approvals.html', {
        'students': Student.objects.waiting().select_related('user', 'class_subjects', 'shift')
        .prefetch_related('your_subjects'),
        'teachers': Teacher.objects.waiting().select_related('user'),
        'guardians': Guardian.objects.waiting().select_related('user').prefetch_related('children'),
        'batches': [(b, b.seats_left()) for b in Batch.objects.select_related('shift')],
    })


def approve(request, person, kind, field):
    setattr(person, field, True)
    if kind == 'student':
        person.batch = Batch.objects.filter(pk=request.POST.get('batch') or None).first() or person.batch
        try:
            person.clean()
        except ValidationError as error:
            messages.error(request, f"{person}: {' '.join(error.messages)}")
            return
    person.save()
    if kind == 'student':
        make_admission_fee(person, timezone.localdate())
    messages.success(request, f"{person} অনুমোদিত হয়েছে। এখন লগইন করে প্যানেল দেখতে পারবে।")


# ------------------------------- Enquiries -------------------------------
def enquiry_page(request):
    if request.method == 'POST':
        enquiry = get_object_or_404(ContactMessage, pk=request.POST.get('id'))
        status = request.POST.get('status')
        if status in dict(ContactMessage.STATUS_CHOICES):
            enquiry.status = status
        try:
            enquiry.free_class_from = parse_date(request.POST.get('free_class_from', ''))
        except ValueError:
            pass
        if enquiry.status == 'trial' and not enquiry.free_class_from:
            enquiry.free_class_from = timezone.localdate()
        enquiry.save()
        messages.success(request, f"{enquiry.name} এর তথ্য সেভ হয়েছে।")
        return redirect(request.get_full_path())
    rows = ContactMessage.objects.all()
    status = request.GET.get('status', '')
    if status in dict(ContactMessage.STATUS_CHOICES):
        rows = rows.filter(status=status)
    return render(request, 'office/enquiries.html', {
        'page': pages(request, rows), 'status': status, 'choices': ContactMessage.STATUS_CHOICES,
    })


# ------------------------------- Students -------------------------------
def admit_page(request):
    """Admission at the desk. ?enquiry= fills the form from a website enquiry."""
    enquiry = chosen(request, 'enquiry', ContactMessage.objects.all())
    start = {'s_name': enquiry.name, 'login_phone': enquiry.phone, 'guardian_phone': enquiry.phone,
             'email': enquiry.email} if enquiry else None
    form = AdmitForm(request.POST or None, initial=start)
    if form.is_valid():
        need(request, 'users.add_customuser')
        student, password = admit_student(form, form.cleaned_data['login_phone'], form.cleaned_data['email'])
        if enquiry:
            enquiry.status = 'admitted'
            enquiry.save(update_fields=['status'])
        show_password_once(request, student, password)
        messages.success(request, f"{student} ভর্তি হয়েছে। আইডি {student.s_id}।")
        return redirect('office_student', student.pk)
    return render(request, 'office/student_form.html', {'form': form, 'enquiry': enquiry})


def student_page(request):
    level = chosen(request, 'level', ClassWithSubject.objects.all())
    batch = chosen(request, 'batch', Batch.objects.all())
    state, text = request.GET.get('state', ''), request.GET.get('q', '').strip()
    rows = Student.objects.filter(s_approval=True, is_active=state != 'left').select_related(
        'user', 'class_subjects', 'batch__shift'
    ).order_by('s_name')
    if level:
        rows = rows.filter(class_subjects=level)
    if batch:
        rows = rows.filter(batch=batch)
    if state == 'extra':
        rows = rows.filter(needs_extra_class=True)
    if text:
        match = Q(s_name__icontains=text) | Q(guardian_phone__contains=text) | Q(user__phone_number__contains=text)
        rows = rows.filter(match | Q(s_id=int(text)) if text.isdecimal() and len(text) < 10 else match)
    if 'csv' in request.GET:
        return csv_response('students', ['আইডি', 'নাম', 'শ্রেণী', 'ব্যাচ', 'অভিভাবকের মোবাইল', 'মোবাইল', 'ছাড় %'], (
            (s.s_id, s.s_name, s.class_subjects, s.batch, s.guardian_phone, s.user.phone_number, s.discount_percent)
            for s in rows
        ))
    return render(request, 'office/students.html', {
        'page': pages(request, rows), 'levels': ClassWithSubject.objects.filter(student__isnull=False).distinct(),
        'batches': Batch.objects.select_related('shift'), 'level': level, 'batch': batch, 'state': state, 'q': text,
    })


@staff_required('users.view_student')
def office_student(request, pk):
    student = get_object_or_404(Student.objects.select_related('user', 'class_subjects', 'batch__shift', 'shift'), pk=pk)
    if request.method == 'POST':
        need(request, 'users.change_student')
        student.is_active = not student.is_active
        try:
            student.clean()
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
        else:
            student.save(update_fields=['is_active', 'updated_at'])
            messages.success(request, "আবার চালু হয়েছে।" if student.is_active else "কোচিং ছেড়েছে হিসেবে রাখা হয়েছে।")
        return redirect('office_student', pk)
    may_see_money = request.user.has_perm('fees.view_fee')
    return render(request, 'office/student.html', {
        'student': student,
        'email': '' if student.user.email.endswith(NO_EMAIL) else student.user.email,
        'attendance': student.attendance.summary(),
        'progress': progress_of(student),
        'fees': student.fees.with_totals().prefetch_related('payments') if may_see_money else None,
        'due': student.fees.total_due() if may_see_money else None,
        'guardians': student.guardian_set.select_related('user'),
        'password': password_to_show(request, student),
    })


@staff_required('users.change_student')
def edit_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = StudentOfficeForm(request.POST or None, instance=student)
    if form.is_valid():
        form.save()
        messages.success(request, "পরিবর্তন সেভ হয়েছে।")
        return redirect('office_student', pk)
    return render(request, 'office/student_form.html', {'form': form, 'student': student})


# ------------------------------- Teachers and guardians -------------------------------
def teacher_page(request):
    rows = Teacher.objects.filter(t_approval=True).select_related('user').order_by('t_name').annotate(
        paid=Sum('payments__amount')
    )
    slots = {}
    for slot in MakeBatch.objects.filter(teacher__in=rows).select_related('subject', 'class_name'):
        slots.setdefault(slot.teacher_id, set()).add(f"{slot.class_name}: {slot.subject}")
    return render(request, 'office/teachers.html', {
        'rows': [(t, sorted(slots.get(t.pk, []))) for t in rows], 'shown': request.session.pop('new_password', None),
    })


def guardian_page(request):
    rows = Guardian.objects.filter(g_approval=True).select_related('user').prefetch_related('children').order_by('g_name')
    return render(request, 'office/guardians.html', {
        'page': pages(request, rows), 'shown': request.session.pop('new_password', None),
    })


# ------------------------------- Passwords -------------------------------
def show_password_once(request, person, password):
    """Kept in the session until the next page takes it out."""
    request.session['new_password'] = {
        'user': person.user_id, 'name': str(person), 'login': person.user.phone_number or person.user.email,
        'password': password,
    }


def password_to_show(request, person):
    shown = request.session.get('new_password')
    return request.session.pop('new_password') if shown and shown['user'] == person.user_id else None


@staff_required('users.change_customuser')
@require_POST
def office_password(request, kind, pk):
    """A new password for somebody who forgot it. Staff accounts are changed only in the admin panel."""
    if kind not in APPROVAL_FIELDS:
        raise Http404
    person = get_object_or_404(APPROVAL_FIELDS[kind][0].objects.select_related('user'), pk=pk)
    if person.user.is_staff or person.user.is_superuser:
        raise PermissionDenied
    show_password_once(request, person, reset_password(person.user))
    return redirect('office_student', pk) if kind == 'student' else redirect('office', f'{kind}s')
