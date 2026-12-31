from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from users.models import Student

from ..decorators import role_required
from .student import SHARED_PAGES, notices_for, render_page


def children_of(user):
    return Student.objects.active().filter(guardian=user.guardian).select_related('class_subjects', 'batch__shift')


@role_required('guardian')
def guardian_dashb(request, page='home'):
    today = timezone.localdate()
    children = [
        {
            'child': child,
            'attendance': child.attendance.filter(date__gte=today.replace(day=1)).summary(),
            'due': child.fees.total_due(),
            'notice': notices_for(child),
        }
        for child in children_of(request.user)
    ]
    return render(request, 'guardian/home.html', {'children': children})


@role_required('guardian')
def guardian_child(request, child_id, page):
    child = get_object_or_404(children_of(request.user), pk=child_id)
    return render_page(request, SHARED_PAGES, page, child, child=child)
