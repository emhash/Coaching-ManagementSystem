"""Attendance, routine, exams and results."""
from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from attendance.models import AbsenceNote, Attendance
from attendance.services import month_sheet
from core.exports import csv_response
from core.schedule import week_of
from core.sms import send_sms, sms_enabled
from core.text import to_bn_digits
from users.models import Batch, ClassWithSubject, CreateExam, MakeBatch, Student
from website.models import SiteInfo

from ...forms import ExamForm, RoutineForm
from ...services import merit_list
from ..teacher import read_day, read_month, register_page
from .tools import chosen, delete_row, need


# ------------------------------- Attendance -------------------------------
def absent_text(student, day, site):
    return (f"{student} {to_bn_digits(f'{day:%d/%m/%Y}')} তারিখে ক্লাসে অনুপস্থিত ছিল। "
            f"কোনো সমস্যা থাকলে জানাবেন। {site.name}, {site.phone}")


def attendance_page(request):
    """A summary of the day; ?batch= opens the register of one batch."""
    batches = Batch.objects.select_related('shift')
    if chosen(request, 'batch', batches):
        if request.method == 'POST':
            need(request, 'attendance.change_attendance')
        return register_page(
            request, 'office/register.html', batches,
            lambda batch: Student.objects.active().filter(batch=batch).select_related('class_subjects').order_by('s_name'),
        )
    today = timezone.localdate()
    day, site = read_day(request.GET.get('date'), today), SiteInfo.load()
    records = Attendance.objects.filter(date=day)
    absent = [
        (record.student, absent_text(record.student, day, site))
        for record in records.filter(status='absent').select_related('student__batch__shift', 'student__class_subjects')
    ]
    if request.method == 'POST' and sms_enabled():
        need(request, 'attendance.change_attendance')
        sent = sum(send_sms(student.guardian_phone, text) for student, text in absent)
        messages.success(request, f"{to_bn_digits(sent)} জন অভিভাবককে SMS পাঠানো হয়েছে।")
        return redirect(request.get_full_path())
    return render(request, 'office/attendance.html', {
        'day': day, 'today': today, 'summary': records.summary(), 'absent': absent, 'sms': sms_enabled(),
        'rows': [
            (batch, batch.student_set.active().count(), records.filter(student__batch=batch).summary())
            for batch in batches
        ],
        'notes': AbsenceNote.objects.on(day).select_related('student'),
    })


def sheet_page(request):
    batches = Batch.objects.select_related('shift')
    batch = chosen(request, 'batch', batches) or batches.first()
    month = read_month(request.GET.get('month'))
    days, rows = month_sheet(Student.objects.active().filter(batch=batch).order_by('s_name'), month)
    if 'csv' in request.GET:
        names = dict(Attendance.STATUS_CHOICES)
        return csv_response(f'attendance-{month:%Y-%m}', ['আইডি', 'নাম', *[f'{d:%d/%m}' for d in days], 'উপস্থিত', 'অনুপস্থিত'], (
            (student.s_id, student, *[names.get(s, '') for s in line], present, absent)
            for student, line, present, absent in rows
        ))
    return render(request, 'teacher/sheet.html', {
        'batches': batches, 'batch': batch, 'month': month, 'days': days, 'rows': rows, 'office': True,
    })


# ------------------------------- Routine -------------------------------
def routine_page(request):
    if request.POST.get('action') == 'delete':
        return delete_row(request, MakeBatch, 'users.delete_makebatch', "ক্লাসটি রুটিন থেকে সরানো হয়েছে।")
    old = chosen(request, 'edit', MakeBatch.objects.all())
    form = RoutineForm(request.POST or None, instance=old)
    if request.method == 'POST':
        need(request, 'users.change_makebatch' if old else 'users.add_makebatch')
        if form.is_valid():
            form.save()
            messages.success(request, "রুটিন সেভ হয়েছে।")
            return redirect('office', 'routine')
    slots = MakeBatch.objects.select_related('batch__shift', 'class_name', 'subject', 'teacher')
    batches = Batch.objects.select_related('shift')
    batch = chosen(request, 'batch', batches)
    if batch:
        slots = slots.filter(batch=batch)
    return render(request, 'office/routine.html', {
        'form': form, 'old': old, 'slots': slots, 'week': week_of(slots), 'today': timezone.localdate().weekday(),
        'batches': batches, 'batch': batch,
    })


# ------------------------------- Exams -------------------------------
def exam_page(request):
    form = ExamForm()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'delete':
            exam = get_object_or_404(CreateExam, pk=request.POST.get('id'))
            if exam.marksofstudent_set.exists():
                messages.error(request, "এই পরীক্ষায় মার্ক দেওয়া হয়েছে, তাই মোছা যাবে না।")
                return redirect(request.path)
            return delete_row(request, CreateExam, 'users.delete_createexam', "পরীক্ষাটি মুছে ফেলা হয়েছে।")
        if action == 'publish':
            need(request, 'users.change_createexam')
            exam = get_object_or_404(CreateExam, pk=request.POST.get('id'))
            exam.is_published = not exam.is_published
            exam.save(update_fields=['is_published'])
            messages.success(request, "ফল প্রকাশ হয়েছে।" if exam.is_published else "ফল আবার লুকানো হয়েছে, মার্ক বদলানো যাবে।")
            return redirect(request.path)
        need(request, 'users.add_createexam')
        form = ExamForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "পরীক্ষা তৈরি হয়েছে। এখন শিক্ষকেরা মার্ক দিতে পারবেন।")
            return redirect(request.path)
    exams = CreateExam.objects.annotate(
        marks=Count('marksofstudent'), students=Count('marksofstudent__std', distinct=True)
    )
    return render(request, 'office/exams.html', {'form': form, 'exams': exams})


def merit_page(request):
    exams = CreateExam.objects.filter(marksofstudent__isnull=False).distinct()
    exam = chosen(request, 'exam', exams) or exams.first()
    levels = ClassWithSubject.objects.filter(student__marksofstudent__exam_type=exam).distinct()
    level = chosen(request, 'level', levels) or levels.first()
    subjects, rows = merit_list(exam, level) if exam and level else ([], [])
    if 'csv' in request.GET and rows:
        return csv_response(f'merit-{exam.pk}', ['স্থান', 'আইডি', 'নাম', *subjects, 'মোট', 'জিপিএ'], (
            (r['position'], r['student'].s_id, r['student'], *[m.mark if m else '' for m in r['marks']], r['total'], r['gpa'])
            for r in rows
        ))
    return render(request, 'office/merit.html', {
        'exams': exams, 'exam': exam, 'levels': levels, 'level': level, 'subjects': subjects, 'rows': rows,
    })
