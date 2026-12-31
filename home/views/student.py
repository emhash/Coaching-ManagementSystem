"""Student panel. Guardians open the same pages for their child, see guardian.py.

To add a page: write a function ``(request, student) -> (template, context)`` and add it to PAGES.
"""
from datetime import timedelta

from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from attendance.models import AbsenceNote
from core.schedule import week_of
from core.text import to_bn_digits
from fees.models import Fee
from users.models import (
    CreateExam,
    ExamSchedule,
    HomeWork,
    HomeWorkSubmission,
    MarksOfStudent,
    NoteAndSheet,
    NoticeForStudent,
    QuizAttempt,
    QuizCategory,
    StudetFeedback,
)
from website.models import Announcement

from ..decorators import role_required
from ..forms import AbsenceForm, FeedbackForm, SubmissionForm
from ..services import QuizError, progress_of, result_of, start_quiz, submit_quiz


def notices_for(student):
    return NoticeForStudent.objects.filter(
        Q(student=student) | Q(batch__isnull=False, batch=student.batch_id), notice_last_for__gte=timezone.localdate()
    ).select_related('teacher')


def office_notices():
    return Announcement.objects.showing('public', 'student')


def quizzes_for(student):
    return QuizCategory.objects.filter(class_name=student.class_subjects_id, subject__in=student.your_subjects.all())


# ------------------------------- Pages -------------------------------
def home_page(request, student):
    today = timezone.localdate()
    return 'student/dash_home.html', {
        'classes': [c for c in student.routine() if c.runs_on(today)],
        'reminders': HomeWork.objects.for_student(student).filter(
            last_day_of_submit__range=(today, today + timedelta(days=2))
        ).exclude(submissions__student=student),
        'open_quizzes': [q for q in quizzes_for(student).exclude(attempts__student=student) if q.state == 'open'],
        'notice': notices_for(student)[:4],
        'announcements': office_notices()[:3],
        'due': student.fees.total_due(),
        'progress': progress_of(student)[-1:],
        'attendance': student.attendance.filter(date__gte=today.replace(day=1)).summary(),
    }


def routine_page(request, student):
    routine = list(student.routine())
    return 'student/routine.html', {
        'week': week_of(routine), 'today': timezone.localdate().weekday(), 'routine': routine,
    }


def homework_page(request, student):
    done = {s.homework_id: s for s in student.submissions.all()}
    return 'student/hw.html', {'hw': [(hw, done.get(hw.pk)) for hw in HomeWork.objects.for_student(student)]}


def sheet_page(request, student):
    return 'student/sheets.html', {'note': NoteAndSheet.objects.for_student(student)}


def schedule_page(request, student):
    return 'student/xm_schedule.html', {'schedule': schedules_for(student)}


def schedules_for(student):
    return ExamSchedule.objects.filter(Q(batch=student.batch_id) | Q(batch__isnull=True))


def mark_page(request, student):
    exams = CreateExam.objects.filter(is_published=True, marksofstudent__std=student).distinct()
    exam_id = request.GET.get('exam_id', '')
    exam = exams.filter(pk=exam_id).first() if exam_id.isdigit() else None
    return 'student/res.html', {
        'exam': exams, 'chosen': exam, 'result': result_of(student, exam) if exam else None,
    }


def result_page(request, student):
    marks = MarksOfStudent.objects.filter(std=student, exam_type__is_published=True).select_related('exam_type')
    return 'student/dash_result.html', {
        'marks': marks.order_by('-exam_type', 'subject'), 'progress': progress_of(student),
    }


def quiz_page(request, student):
    taken = {a.quiz_id: a for a in student.quiz_attempts.all()}
    return 'student/quiz.html', {'quizzes': [(q, taken.get(q.pk)) for q in quizzes_for(student)]}


def attendance_page(request, student):
    records = student.attendance.all()
    month = records.filter(date__gte=timezone.localdate().replace(day=1))
    return 'student/attendance.html', {
        'month': month.summary(), 'overall': records.summary(), 'records': records[:60],
    }


def fees_page(request, student):
    return 'student/fees.html', {
        'fees': Fee.objects.filter(student=student).with_totals().prefetch_related('payments'),
        'due': student.fees.total_due(),
    }


def leave_page(request, student):
    form = AbsenceForm(request.POST or None, instance=AbsenceNote(student=student, sent_by=request.user))
    if form.is_valid():
        form.save()
        messages.success(request, "আবেদন অফিসে পৌঁছেছে। শিক্ষক হাজিরা নেওয়ার সময় এটি দেখবেন।")
        return redirect(request.path)
    return 'student/leave.html', {'form': form, 'notes': student.absence_notes.all(), 'today': timezone.localdate()}


def notice_page(request, student):
    return 'student/notice.html', {'notice': notices_for(student), 'announcements': office_notices()}


def card_page(request, student):
    return 'student/id_card.html', {}


def message_page(request, student):
    return 'student/dash_message.html', {'all_message': student.messageforstudent_set.all()}


def feedback_page(request, student):
    feedback = StudetFeedback.objects.filter(student=student).first() or StudetFeedback(student=student)
    form = FeedbackForm(request.POST or None, instance=feedback)
    if form.is_valid():
        form.instance.already_rated = True
        form.instance.show_on_website = False  # changed text is looked at again before it goes public
        form.save()
        messages.success(request, "ধন্যবাদ! তোমার মতামত আমরা পেয়েছি।")
        return redirect('student_dashb', 'feedback')
    return 'student/dash_feedback.html', {'data': feedback, 'form': form}


# Pages a guardian can open for the child
SHARED_PAGES = {
    'routine': routine_page, 'hw': homework_page, 'sheet': sheet_page,
    'xm_schedule': schedule_page, 'mark': mark_page, 'result': result_page, 'quiz': quiz_page,
    'attendance': attendance_page, 'fees': fees_page, 'card': card_page, 'leave': leave_page,
}
PAGES = {**SHARED_PAGES, 'home': home_page, 'notice': notice_page, 'message': message_page, 'feedback': feedback_page}


def render_page(request, pages, page, student, **extra):
    if page not in pages:
        raise Http404
    answer = pages[page](request, student)
    if not isinstance(answer, tuple):
        return answer  # a redirect after saving a form
    template, context = answer
    return render(request, template, {'student': student, **extra, **context})


@role_required('student')
def student_dashb(request, page='home'):
    if page == 'settings':
        return redirect('edit_profile')
    if page == 'change_password':
        return redirect('change_password')
    return render_page(request, PAGES, page, request.user.student)


# ------------------------------- Homework and quiz -------------------------------
@role_required('student')
def view_hw(request, hw_id):
    student = request.user.student
    homework = get_object_or_404(HomeWork.objects.for_student(student), id=hw_id)
    submission = HomeWorkSubmission.objects.filter(homework=homework, student=student).first()
    can_submit = homework.is_open and not (submission and submission.is_checked)
    form = None
    if can_submit:
        form = SubmissionForm(
            request.POST or None, request.FILES or None,
            instance=submission or HomeWorkSubmission(homework=homework, student=student),
        )
        if form.is_valid():
            form.save()
            messages.success(request, "তোমার বাড়ির কাজ জমা হয়েছে।")
            return redirect('view_hw', hw_id)
    return render(request, 'student/view_hw.html', {
        'student': student, 'detail_hw': homework, 'submission': submission, 'form': form,
    })


@role_required('student')
def take_quiz(request, q_id):
    student = request.user.student
    quiz = get_object_or_404(quizzes_for(student), uid=q_id)
    attempt = QuizAttempt.objects.filter(quiz=quiz, student=student).first()
    try:
        if request.method == 'POST':
            attempt = start_quiz(quiz, student)
            if 'start' in request.POST:
                return redirect('take_quiz', q_id)
            if submit_quiz(attempt, {k[2:]: v for k, v in request.POST.items() if k.startswith('q_')}):
                messages.error(request, "সময় শেষ হওয়ার পরে জমা হয়েছে, তাই উত্তরগুলো ধরা হয়নি।")
            return redirect('quiz_result', q_id)
        if attempt is None and quiz.state != 'open':
            raise QuizError("এই কুইজ এখন খোলা নেই।")
        if attempt and not attempt.submitted_at and attempt.is_overdue:
            submit_quiz(attempt, {})
            return redirect('quiz_result', q_id)
    except QuizError as error:
        messages.error(request, str(error))
        return redirect('student_dashb', 'quiz')
    if attempt and attempt.submitted_at:
        return redirect('quiz_result', q_id)
    seconds = max(0, int((attempt.deadline - timezone.now()).total_seconds())) if attempt else 0
    return render(request, 'student/take_quiz.html', {
        'student': student, 'quiz': quiz, 'attempt': attempt, 'seconds': seconds,
    })


@role_required('student')
def quiz_result(request, q_id):
    student = request.user.student
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related('quiz'), quiz=q_id, student=student, submitted_at__isnull=False
    )
    # While others may still be writing, the answers stay hidden
    show_answers = attempt.quiz.end_at is None or attempt.quiz.state == 'over'
    return render(request, 'student/quiz_result.html', {
        'student': student, 'attempt': attempt, 'quiz': attempt.quiz, 'show_answers': show_answers,
        'score_text': f"{to_bn_digits(attempt.score)}/{to_bn_digits(attempt.quiz.total_marks)}",
        'picked': set(attempt.answers.values_list('answer', flat=True)),
    })
