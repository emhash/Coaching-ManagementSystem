"""Office panel for staff. Built like the other panels: a page is ``(request) -> response`` in one of the files here.

Each page has the Django permission that is needed to open it. A page that changes something checks its own
"change" permission with ``need``. Rare settings stay in the Django admin panel.
"""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404

from . import money, people, study, talk
from .money import collect  # noqa: F401
from .people import edit_student, office_password, office_student  # noqa: F401

# page: (view, permission)
PAGES = {
    'home': (people.home_page, None),
    'approvals': (people.approval_page, 'users.change_student'),
    'enquiries': (people.enquiry_page, 'website.change_contactmessage'),
    'admit': (people.admit_page, 'users.add_student'),
    'students': (people.student_page, 'users.view_student'),
    'teachers': (people.teacher_page, 'users.view_teacher'),
    'guardians': (people.guardian_page, 'users.view_guardian'),
    'attendance': (study.attendance_page, 'attendance.view_attendance'),
    'attendance_sheet': (study.sheet_page, 'attendance.view_attendance'),
    'routine': (study.routine_page, 'users.view_makebatch'),
    'exams': (study.exam_page, 'users.view_createexam'),
    'merit': (study.merit_page, 'users.view_marksofstudent'),
    'fees': (money.fee_page, 'fees.view_fee'),
    'accounts': (money.accounts_page, 'fees.view_expense'),
    'notices': (talk.notice_page, 'website.view_announcement'),
    'messages': (talk.message_page, 'users.add_messageforstudent'),
    'leaves': (talk.leave_page, 'users.view_applyforleave'),
    'feedback': (talk.feedback_page, 'users.view_studetfeedback'),
}


@login_required
def office(request, page='home'):
    if page not in PAGES:
        raise Http404
    view, permission = PAGES[page]
    if not request.user.is_staff or (permission and not request.user.has_perm(permission)):
        raise PermissionDenied
    return view(request)
