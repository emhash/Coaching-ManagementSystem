from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone
from django.views.generic import TemplateView

from apps.users.mixins import ApprovedUserMixin, Role, StudentScopedMixin
from apps.users.policies import visible_students
from apps.website.models import SiteSettings

from .forms import RegisterForm, RegisterSelectForm
from .services import notify_absent, save_attendance, summary


class RegisterView(ApprovedUserMixin, TemplateView):
    """GET ?date=&batch=&class_level= opens a register, POST saves it."""

    template_name = "attendance/register.html"
    roles = (Role.TEACHER, Role.MANAGER)

    def dispatch(self, request, *args, **kwargs):
        self.selector = self.register = None
        return super().dispatch(request, *args, **kwargs)

    def load(self, data=None):
        query = self.request.GET
        self.selector = RegisterSelectForm(
            query if "batch" in query else None, user=self.request.user, initial={"date": timezone.localdate()}
        )
        if self.selector.is_valid():
            chosen = self.selector.cleaned_data
            students = visible_students(self.request.user).active().filter(batch=chosen["batch"])
            if chosen["class_level"]:
                students = students.filter(class_level=chosen["class_level"])
            self.register = RegisterForm(data, students=students, day=chosen["date"])

    def get(self, request, *args, **kwargs):
        self.load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.load(request.POST)
        if self.register is not None and self.register.is_valid():
            day = self.selector.cleaned_data["date"]
            absent = save_attendance(day, self.register.statuses(), request.user)
            messages.success(request, "হাজিরা সংরক্ষণ হয়েছে।")
            if self.register.cleaned_data.get("notify"):
                sent = notify_absent(absent, day, SiteSettings.load().short_name)
                messages.info(request, f"{sent} জন অভিভাবককে SMS পাঠানো হয়েছে।")
            return redirect(request.get_full_path())
        messages.error(request, "হাজিরা সংরক্ষণ হয়নি। প্রতিটি শিক্ষার্থীর অবস্থা বেছে আবার চেষ্টা করুন।")
        return self.render_to_response(self.get_context_data())

    def get_context_data(self, **kwargs):
        return super().get_context_data(selector=self.selector, register=self.register, **kwargs)


class StudentAttendanceView(StudentScopedMixin, TemplateView):
    template_name = "attendance/student.html"
    active_tab = "attendance"

    def get_context_data(self, **kwargs):
        records = self.student.attendance.all()
        month_start = timezone.localdate().replace(day=1)
        return super().get_context_data(
            overall=summary(records),
            this_month=summary(records.filter(date__gte=month_start)),
            records=records[:60],
            **kwargs,
        )
