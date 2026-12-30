from apps.communication.models import LeaveApplication
from apps.users.models import Guardian, Student, Teacher
from apps.website.models import Enquiry


def pending_people():
    return {
        "students": Student.objects.pending().select_related("user", "class_level", "shift"),
        "teachers": Teacher.objects.filter(is_approved=False, profile_completed=True).select_related("user"),
        "guardians": Guardian.objects.filter(is_approved=False, profile_completed=True)
        .select_related("user").prefetch_related("children"),
    }


def menu_counts(user):
    counts = {"unread": user.received_messages.filter(read_at__isnull=True).count()}
    if user.is_manager:
        counts.update(
            pending=sum(people.count() for people in pending_people().values()),
            enquiries=Enquiry.objects.filter(status=Enquiry.Status.NEW).count(),
            leaves=LeaveApplication.objects.filter(status=LeaveApplication.Status.PENDING).count(),
        )
    return counts
