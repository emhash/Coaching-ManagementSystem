"""Teacher panel. To add a page: write ``(request, teacher) -> response`` and add it to PAGES."""
from datetime import datetime, timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from attendance.forms import RegisterForm
from attendance.services import month_sheet
from core.schedule import week_of
from users.models import (
    Answer,
    Batch,
    CreateExam,
    HomeWork,
    HomeWorkSubmission,
    MakeBatch,
    MarksOfStudent,
    NoteAndSheet,
    NoticeForStudent,
    Question,
    QuizCategory,
    Student,
    Subjects,
)
from website.models import Announcement

from ..decorators import role_required
from ..forms import ApplyLeaveForm, HomeWorkForm, MarkSheetForm, NoteAndSheetForm, NoticeForm, QuestionForm, QuizForm


def read_day(text, today):
    """A date from the address bar; today when it is missing, wrong or in the future."""
    try:
        return min(parse_date(text or '') or today, today)
    except ValueError:
        return today


def read_month(text):
    """'2026-12' -> the first day of that month; the current month when it is missing or wrong."""
    try:
        return datetime.strptime(text or '', '%Y-%m').date()
    except ValueError:
        return timezone.localdate().replace(day=1)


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
        'newuser': new_students[:6],
        'to_check': HomeWorkSubmission.objects.filter(homework__teacher=teacher, is_checked=False).count(),
        'student_count': Student.objects.of_teacher(teacher).count(),
        'open_exams': CreateExam.objects.filter(is_published=False).count(),
        'announcements': Announcement.objects.showing('public', 'teacher')[:3],
        'weekday': now.weekday(),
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
    """Homework and notes work the same way: a form on top and the teacher's own list below. ?edit=pk changes one."""

    def view(request, teacher):
        edit = request.GET.get('edit', '')
        old = get_object_or_404(form_class.Meta.model, pk=edit, teacher=teacher) if edit.isdigit() else None
        form = form_class(request.POST or None, request.FILES or None, teacher=teacher, instance=old)
        if form.is_valid():
            form.save()
            messages.success(request, "পরিবর্তন সেভ হয়েছে।" if old else success)
            return redirect('teacher_dashb', page)
        return render(request, template, {'form': form, 'old': old, 'subs': queryset(teacher)})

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
    routine = list(routine_of(teacher))
    return render(request, 'teacher/routine.html', {
        'week': week_of(routine), 'today': timezone.localdate().weekday(), 'routine': routine,
    })


def notice_page(request, teacher):
    form = NoticeForm(request.POST or None, teacher=teacher)
    if form.is_valid():
        form.save()
        messages.success(request, "নোটিশ পাঠানো হয়েছে।")
        return redirect('teacher_dashb', 'notice')
    notices = teacher.noticeforstudent_set.select_related('student', 'batch__shift')
    return render(request, 'teacher/notice_for_std.html', {'form': form, 'notices': notices})


def register_page(request, template, batches, students_of, **extra):
    """The attendance register, for teachers and for the office. ?batch=&date= opens it, POST saves it.

    ``students_of(batch)`` gives the students this person may mark.
    """
    today = timezone.localdate()
    day = read_day(request.GET.get('date'), today)
    batch_id = request.GET.get('batch', '')
    batch = batches.filter(pk=batch_id).first() if batch_id.isdigit() else None
    form = None
    if batch:
        form = RegisterForm(request.POST or None, students=students_of(batch), day=day)
        if form.is_valid():
            form.save(request.user)
            messages.success(request, "হাজিরা সেভ হয়েছে।")
            return redirect(request.get_full_path())
    return render(request, template, {
        'batches': batches, 'batch': batch, 'day': day, 'today': today, 'form': form, **extra,
    })


def batches_of(teacher):
    return Batch.objects.filter(makebatch__teacher=teacher).select_related('shift').distinct()


def attendance_page(request, teacher):
    return register_page(
        request, 'teacher/attendance.html', batches_of(teacher),
        lambda batch: Student.objects.of_teacher(teacher).filter(batch=batch).select_related('class_subjects'),
    )


def sheet_page(request, teacher):
    """Attendance of a whole month in one table."""
    batches = batches_of(teacher)
    batch_id = request.GET.get('batch', '')
    batch = batches.filter(pk=batch_id).first() if batch_id.isdigit() else batches.first()
    month = read_month(request.GET.get('month'))
    days, rows = month_sheet(Student.objects.of_teacher(teacher).filter(batch=batch).order_by('s_name'), month)
    return render(request, 'teacher/sheet.html', {
        'batches': batches, 'batch': batch, 'month': month, 'days': days, 'rows': rows,
    })


# ------------------------------- Marks -------------------------------
def mark_page(request, teacher):
    """Every class and subject of the teacher, with how many marks are written for each open exam."""
    exams = list(CreateExam.objects.filter(is_published=False))
    papers = {}
    for slot in routine_of(teacher).filter(subject__isnull=False):
        papers.setdefault((slot.batch.shift, slot.class_name, slot.subject), set()).add(slot.batch_id)
    rows = []
    for (shift, level, subject), batches in papers.items():
        students = Student.objects.active().filter(batch__in=batches, class_subjects=level, your_subjects=subject)
        total = students.count()
        done = dict(MarksOfStudent.objects.filter(
            std__in=students, subject=subject.name, exam_type__in=exams
        ).values_list('exam_type').annotate(Count('pk')))
        rows.append({
            'shift': shift, 'level': level, 'subject': subject, 'total': total,
            'exams': [(exam, done.get(exam.pk, 0)) for exam in exams],
        })
    return render(request, 'teacher/add_mark.html', {'rows': rows, 'exams': exams})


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
    'note': note_page, 'notice': notice_page, 'attendance': attendance_page, 'attendance_sheet': sheet_page,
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


@role_required('teacher')
@require_POST
def delete_quiz(request, q_id):
    quiz = get_object_or_404(QuizCategory, pk=q_id, teacher=request.user.teacher)
    if quiz.is_locked:
        messages.error(request, "শিক্ষার্থীরা অংশ নিয়েছে, তাই কুইজটি মোছা যাবে না।")
    else:
        quiz.delete()
        messages.success(request, "কুইজটি মুছে ফেলা হয়েছে।")
    return redirect('teacher_dashb', 'quiz')


@role_required('teacher')
def teacher_student(request, pk):
    """One of the teacher's own students: attendance, homework and marks in this teacher's subjects."""
    teacher = request.user.teacher
    student = get_object_or_404(Student.objects.of_teacher(teacher).select_related('class_subjects', 'batch'), pk=pk)
    subjects = Subjects.objects.filter(makebatch__teacher=teacher).distinct()
    homework = HomeWork.objects.for_student(student).filter(teacher=teacher)
    done = {s.homework_id: s for s in student.submissions.filter(homework__in=homework)}
    return render(request, 'teacher/student.html', {
        'student': student,
        'attendance': student.attendance.summary(),
        'records': student.attendance.all()[:10],
        'marks': MarksOfStudent.objects.filter(
            std=student, subject__in=subjects.values('name')
        ).select_related('exam_type').order_by('-exam_type'),
        'homework': [(hw, done.get(hw.pk)) for hw in homework[:10]],
    })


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
