from django.utils.functional import SimpleLazyObject

from users.models import MessageForStudent, MessageForTeacher
from website.models import SiteInfo


def common_data(request):
    """Site info for every page, and the unread message count for the panels. Runs only when used."""
    context = {"site": SimpleLazyObject(SiteInfo.load)}
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.profile:
        return context
    if user.role == "student":
        context["unviewed_msg_std"] = SimpleLazyObject(
            lambda: MessageForStudent.objects.filter(message_for=user.student, visited=False).count()
        )
    elif user.role == "teacher":
        context["unviewed_msg"] = SimpleLazyObject(
            lambda: MessageForTeacher.objects.filter(message_for=user.teacher, visited=False).count()
        )
    return context
