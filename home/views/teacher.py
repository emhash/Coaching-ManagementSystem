"""Teacher panel. To add a page: write ``(request, teacher) -> response`` and add it to PAGES."""
from datetime import datetime, timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from attendance.forms import RegisterForm
from users.models import (
    Answer,
    Batch,
    ClassWithSubject,
    CreateExam,
    HomeWork,
    HomeWorkSubmission,
    MakeBatch,
    NoteAndSheet,
    NoticeForStudent,
    Question,
    QuizCategory,
    Shift,
    Student,
    Subjects,
)

from ..decorators import role_required
from ..forms import ApplyLeaveForm, HomeWorkForm, MarkSheetForm, NoteAndSheetForm, NoticeForm, QuestionForm, QuizForm


def routine_of(teacher):
    return MakeBatch.objects.filter(teacher=teacher).select_related('batch__shift', 'class_name', 'subject')


# ------------------------------- Pages -------------------------------
def home_page(request, teacher):
    now = timezone.localtime()
    today = [c for c in routine_of(teacher) if c.runs_on(now.date())]
    soon = (datetime.combine(now.date(), now.time()) + timedelta(hours=1)).time()
    if soon < now.time():  # the next hour is after midnight
        soon = now.time().max
    new_students = Student.objects.of_teacher(teacher).select_related('user').order_by('-created_at')
    return render(request, 'teacher/dashboard.html', {
        'today': today,
        'reminders': [c for c in today if c.start_class and now.time() <= c.start_class <= soon],
        'newuser': Paginator(new_students, 6).get_page(request.GET.get('page')),
        'to_check': HomeWorkSubmission.objects.filter(homework__teacher=teacher, is_checked=False).count(),
    })


def message_page(request, teacher):
    return render(request, 'teacher/msg.html', {'all_message': teacher.messageforteacher_set.all()})


def leave_page(request, teacher):
    form = ApplyLeaveForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.instance.teacher = teacher
        form.save()
        messages.success(request, "আপনার আবেদন এডমিনের কাছে জমা হয়েছে।")
        return redirect('teacher_dashb', 'apply_leave')
    return render(request, 'teacher/apply_leave.html', {'form': form, 'leaves': teacher.applyforleave_set.all()})


def teaching_page(form_class, template, page, queryset, success):
    """Homework and notes work the same way: a form on top and the teacher's own list below."""

    def view(request, teacher):
        form = form_class(request.POST or None, request.FILES or None, teacher=teacher)
        if form.is_valid():
            form.save()
            messages.success(request, success)
            return redirect('teacher_dashb', page)
        return render(request, template, {'form': form, 'subs': queryset(teacher)})

    return view


homework_page = teaching_page(
    HomeWorkForm, 'teacher/hw.html', 'hw',
    lambda t: t.homework_set.select_related('batch__shift', 'for_class', 'subject').annotate(got=Count('submissions')),
    "বাড়ির কাজ দেওয়া হয়েছে।",
)
note_page = teaching_page(
    NoteAndSheetForm, 'teacher/note.html', 'note',
    lambda t: t.noteandsheet_set.select_related('batch__shift', 'for_class', 'subject'),
    "শিট আপলোড হয়েছে।",
)


def quiz_page(request, teacher):
    form = QuizForm(request.POST or None, teacher=teacher)
    if form.is_valid():
        quiz = form.save()
        messages.success(request, "কুইজ তৈরি হয়েছে। এবার প্রশ্ন যোগ করুন।")
        return redirect('make_question', quiz.pk)
    quizes = teacher.quizcategory_set.select_related('class_name', 'subject')
    return render(request, 'teacher/quiz.html', {'form': form, 'quizes': quizes})


def student_page(request, teacher):
    students = Student.objects.of_teacher(teacher).select_related('user', 'class_subjects', 'batch__shift')
    return render(request, 'teacher/your_student.html', {'students': students})


def wallet_page(request, teacher):
    payments = teacher.payments.all()
    total = payments.aggregate(total=Sum('amount'))['total'] or 0
    return render(request, 'teacher/wallet.html', {'payments': payments, 'total': total, 'teacher': teacher})


def routine_page(request, teacher):
    return render(request, 'teacher/routine.html', {'routine': routine_of(teacher)})


def subject_page(request, teacher):
    return render(request, 'teacher/your_subject.html', {'subs': routine_of(teacher)})


def notice_page(request, teacher):
    form = NoticeForm(request.POST or None, teacher=teacher)
    if form.is_valid():
        form.save()
        messages.success(request, "নোটিশ পাঠানো হয়েছে।")
        return redirect('teacher_dashb', 'notice')
    notices = teacher.noticeforstudent_set.select_related('student', 'batch__shift')
    return render(request, 'teacher/notice_for_std.html', {'form': form, 'notices': notices})


def attendance_page(request, teacher):
    """?batch=&date= opens the register, POST saves it."""
    batches = Batch.objects.filter(makebatch__teacher=teacher).select_related('shift').distinct()
    today = timezone.localdate()
    try:
        day = parse_date(request.GET.get('date', '')) or today
    except ValueError:
        day = today
    day = min(day, today)  # no attendance for tomorrow
    batch_id = request.GET.get('batch', '')
    batch = batches.filter(pk=batch_id).first() if batch_id.isdigit() else None
    form = None
    if batch:
        students = Student.objects.of_teacher(teacher).filter(batch=batch).select_related('class_subjects')
        form = RegisterForm(request.POST or None, students=students, day=day)
        if form.is_valid():
            form.save(request.user)
            messages.success(request, "হাজিরা সেভ হয়েছে।")
            return redirect(request.get_full_path())
    return render(request, 'teacher/attendance.html', {
        'batches': batches, 'batch': batch, 'day': day, 'today': today, 'form': form,
    })


# ------------------------------- Marks: shift > class > subject > exam > students -------------------------------
def mark_page(request, teacher):
    shifts = Shift.objects.filter(batch__makebatch__teacher=teacher).distinct()
    return render(request, 'teacher/add_mark.html', {'data': shifts})


@role_required('teacher')
def add_mark1(request, shift):
    classes = ClassWithSubject.objects.filter(
        makebatch__in=MakeBatch.objects.filter(teacher=request.user.teacher, batch__shift=shift)
    ).distinct()
    return render(request, 'teacher/add_mark1.html', {'data': classes, 'shift': get_object_or_404(Shift, pk=shift)})


@role_required('teacher')
def add_mark2(request, shift, cls):
    subjects = Subjects.objects.filter(
        makebatch__in=MakeBatch.objects.filter(teacher=request.user.teacher, batch__shift=shift, class_name=cls)
    ).distinct()
    return render(request, 'teacher/add_mark2.html', {
        'data': subjects, 'shift': get_object_or_404(Shift, pk=shift), 'c_id': cls,
    })


@role_required('teacher')
def add_mark3(request, shift, cls, subject):
    return render(request, 'teacher/add_mark3.html', {
        'exam': CreateExam.objects.filter(is_published=False), 'shift': shift, 'cls': cls, 'subject': subject,
    })


@role_required('teacher')
def add_mark4(request, shift, cls, subject, exam):
    slots = routine_of(request.user.teacher).filter(batch__shift=shift, class_name=cls, subject=subject)
    slot = slots.first()
    if slot is None:
        raise Http404
    # A published result can no longer be changed
    the_exam = get_object_or_404(CreateExam, pk=exam, is_published=False)
    students = Student.objects.active().filter(
        batch__in=slots.values('batch'), class_subjects=cls, your_subjects=subject
    ).select_related('batch')
    form = MarkSheetForm(request.POST or None, students=students, exam=the_exam, subject=slot.subject)
    if form.is_valid():
        form.save()
        messages.success(request, "মার্কস সেভ হয়েছে।")
        return redirect(request.path)
    return render(request, 'teacher/add_mark4.html', {'form': form, 'exam': the_exam, 'slot': slot})


PAGES = {
    'home': home_page, 'add_mark': mark_page, 'msg': message_page, 'apply_leave': leave_page, 'hw': homework_page,
    'quiz': quiz_page, 'your_student': student_page, 'wallet': wallet_page, 'routine': routine_page,
    'your_subject': subject_page, 'note': note_page, 'notice': notice_page, 'attendance': attendance_page,
}


@role_required('teacher')
def teacher_dashb(request, page='home'):
    if page == 'all_setting':
        return redirect('edit_profile')
    if page not in PAGES:
        raise Http404
    return PAGES[page](request, request.user.teacher)


# ------------------------------- Delete own things -------------------------------
def delete_own(model, page, text):
    """A POST-only view that deletes the teacher's own row and returns to ``page``."""

    @role_required('teacher')
    @require_POST
    def view(request, pk):
        get_object_or_404(model, pk=pk, teacher=request.user.teacher).delete()
        messages.success(request, text)
        return redirect('teacher_dashb', page)

    return view


delete_notice = delete_own(NoticeForStudent, 'notice', "এই নোটিশটি মুছে ফেলা হয়েছে।")
delete_note = delete_own(NoteAndSheet, 'note', "এই নোট সফলভাবে মুছে ফেলা হয়েছে।")
delete_hw = delete_own(HomeWork, 'hw', "এই বাড়ির কাজটি মুছে ফেলা হয়েছে।")


# ------------------------------- Homework check -------------------------------
@role_required('teacher')
def check_hw(request, hw_id):
    teacher = request.user.teacher
    homework = get_object_or_404(HomeWork, pk=hw_id, teacher=teacher)
    if request.method == 'POST':
        submission = get_object_or_404(homework.submissions, pk=request.POST.get('id'))
        submission.comment = request.POST.get('comment', '')[:250]
        submission.is_checked = True
        submission.save()
        messages.success(request, f"{submission.student} এর কাজ দেখা হয়েছে।")
        return redirect('check_hw', hw_id)
    submissions = homework.submissions.select_related('student')
    missing = Student.objects.active().filter(
        batch=homework.batch_id, class_subjects=homework.for_class_id, your_subjects=homework.subject_id
    ).exclude(submissions__homework=homework)
    return render(request, 'teacher/check_hw.html', {
        'homework': homework, 'submissions': submissions, 'missing': missing,
    })


# ------------------------------- Quiz questions -------------------------------
@role_required('teacher')
def question_and_answer_make_by_teacher(request, q_id):
    quiz = get_object_or_404(QuizCategory, uid=q_id, teacher=request.user.teacher)
    options = request.GET.get('options', '')
    form = QuestionForm(request.POST or None, options=int(options) if options.isdigit() else 4)
    if request.method == 'POST' and quiz.is_locked:
        messages.error(request, "শিক্ষার্থীরা অংশ নিয়েছে, তাই প্রশ্ন আর বদলানো যাবে না।")
        return redirect('make_question', q_id)
    if form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            question = Question.objects.create(
                category=quiz, ques_name=data['ques_name'], mark=data['mark'],
                how_many_answer_for_this_ques=len(data['options']),
            )
            for text, is_correct in data['options']:
                Answer.objects.create(qustion=question, answer=text, is_correct=is_correct)
        messages.success(request, "প্রশ্ন যোগ হয়েছে।")
        return redirect(request.get_full_path())
    return render(request, 'teacher/question.html', {
        'quiz': quiz, 'form': form,
        'attempts': quiz.attempts.filter(submitted_at__isnull=False).select_related('student'),
    })


@role_required('teacher')
@require_POST
def delete_question(request, q_id):
    question = get_object_or_404(Question, uid=q_id, category__teacher=request.user.teacher)
    if question.category.is_locked:
        messages.error(request, "শিক্ষার্থীরা অংশ নিয়েছে, তাই প্রশ্ন আর মোছা যাবে না।")
    else:
        question.delete()
        messages.success(request, "এই প্রশ্নটি ডিলিট করা হয়েছে")
    return redirect('make_question', question.category_id)
