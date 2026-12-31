from django.utils.functional import SimpleLazyObject

from users.models import (
    ApplyForLeave,
    Guardian,
    HomeWorkSubmission,
    MessageForStudent,
    MessageForTeacher,
    Student,
    Teacher,
)
from website.models import ContactMessage, SiteInfo


def badges(user):
    """Numbers beside the menu lines: things that wait for this person."""
    if user.role == "student" and user.profile:
        return {"messages": MessageForStudent.objects.filter(message_for=user.student, visited=False).count()}
    if user.role == "teacher" and user.profile:
        return {
            "messages": MessageForTeacher.objects.filter(message_for=user.teacher, visited=False).count(),
            "homework": HomeWorkSubmission.objects.filter(homework__teacher=user.teacher, is_checked=False).count(),
        }
    if user.is_staff:
        return {
            "approvals": sum(m.objects.waiting().count() for m in (Student, Teacher, Guardian)),
            "enquiries": ContactMessage.objects.filter(status="new").count(),
            "leaves": ApplyForLeave.objects.filter(status="pending").count(),
        }
    return {}


def common_data(request):
    """Site info for every page and the badges for the panels. Each one runs only when a page uses it."""
    context = {"site": SimpleLazyObject(SiteInfo.load)}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        context["badges"] = SimpleLazyObject(lambda: badges(user))
    return context
