"""Everything that is sent as a file, and the check of who may have it."""
import posixpath
from pathlib import PurePosixPath

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.views.static import serve

from fees.models import Payment
from users.models import ApplyForLeave, ExamSchedule, HomeWorkSubmission, NoteAndSheet

from .guardian import children_of
from .student import schedules_for


def students_behind(user):
    """The student, or the guardian's children."""
    if not user.is_approved:
        return []
    if user.role == 'student':
        return [user.student]
    return list(children_of(user)) if user.role == 'guardian' else []


def may_have_note(user, note):
    if user.role == 'teacher':
        return user.is_approved and note.teacher_id == user.teacher.pk
    return any(NoteAndSheet.objects.for_student(s).filter(pk=note.pk).exists() for s in students_behind(user))


def may_have_schedule(user, schedule):
    if user.role == 'teacher':
        return user.is_approved
    return any(schedules_for(s).filter(pk=schedule.pk).exists() for s in students_behind(user))


def may_have_submission(user, submission):
    if user.role == 'teacher':
        return user.is_approved and submission.homework.teacher_id == user.teacher.pk
    return submission.student in students_behind(user)


def may_have_leave_paper(user, leave):
    return leave.teacher.user_id == user.pk


# name used in the URL: (model, file field, permission check)
FILES = {
    'NoteAndSheet': (NoteAndSheet, 'upload_note', may_have_note),
    'ExamSchedule': (ExamSchedule, 'file', may_have_schedule),
    'HomeWorkSubmission': (HomeWorkSubmission, 'file', may_have_submission),
    'ApplyForLeave': (ApplyForLeave, 'attachment', may_have_leave_paper),
}


@login_required
def downloadfile(request, the_model, id):
    if the_model not in FILES:
        raise Http404
    model, field, allowed = FILES[the_model]
    try:
        row = get_object_or_404(model, pk=id)  # most have a number, leave papers have a UUID
    except (ValueError, ValidationError) as error:
        raise Http404 from error
    file = getattr(row, field)
    if not file or not (request.user.is_staff or allowed(request.user, row)):
        raise Http404
    try:
        return FileResponse(file.open('rb'), as_attachment=True, filename=PurePosixPath(file.name).name)
    except FileNotFoundError as error:
        raise Http404 from error


def media(request, path):
    """Pictures are public. Notes, homework and papers are not: those go through downloadfile."""
    # Clean the path the same way serve() does, or "media//notes/x.pdf" would slip through
    path = posixpath.normpath(path.replace('\\', '/')).lstrip('/')
    folder = path.split('/')[0].lower()  # some systems ignore upper and lower case
    if (folder == '..' or folder in settings.PROTECTED_MEDIA) and not request.user.is_staff:
        raise Http404
    return serve(request, path, document_root=settings.MEDIA_ROOT)


@login_required
def receipt(request, pk):
    payment = get_object_or_404(Payment.objects.select_related('fee__student'), pk=pk)
    if not request.user.is_staff and payment.fee.student not in students_behind(request.user):
        raise Http404
    return render(request, 'student/receipt.html', {'payment': payment, 'balance': payment.fee.balance()})
