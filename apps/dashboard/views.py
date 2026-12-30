from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import FormView, ListView, TemplateView, UpdateView, View

from apps.academics.models import Batch, Homework, RoutineSlot
from apps.academics.selectors import on_day, slots_for_student, slots_for_teacher
from apps.attendance.models import Attendance
from apps.attendance.services import summary as attendance_summary
from apps.communication.models import Feedback, LeaveApplication, Notice
from apps.exams.services import published_results
from apps.finance.services import create_admission_invoice, month_summary, total_due
from apps.quizzes.models import Quiz
from apps.users.forms import StudentAdmissionForm, StudentApprovalForm
from apps.users.mixins import ApprovedUserMixin, ManagerRequiredMixin, StudentScopedMixin
from apps.users.models import CustomUser, Guardian, Student, Teacher
from apps.users.services import admit_student, reset_password
from apps.website.forms import SiteSettingsForm
from apps.website.models import Enquiry, SiteSettings

from .selectors import menu_counts, pending_people


# --- Home page per role ------------------------------------------------------------
def student_snapshot(student):
    """What the student and the guardian both see first."""
    today = timezone.localdate()
    submitted = student.submissions.values("homework")
    taken = student.quiz_attempts.filter(submitted_at__isnull=False).values("quiz")
    results = published_results(student)
    return {
        "student": student,
        "classes": on_day(slots_for_student(student), today),
        "homework": Homework.objects.for_student(student).filter(due_date__gte=today)
        .exclude(pk__in=submitted).order_by("due_date"),
        "quizzes": [q for q in Quiz.objects.for_student(student).exclude(pk__in=taken) if q.is_open],
        "attendance": attendance_summary(student.attendance.filter(date__gte=today.replace(day=1))),
        "due": total_due([student]),
        "last_result": results[0] if results else None,
    }


def student_home(user):
    snap = student_snapshot(user.student)
    return {**snap, "snap": snap, "notices": Notice.objects.visible_to(user)[:4]}


def guardian_home(user):
    children = user.guardian.children.filter(is_approved=True).select_related("class_level", "batch")
    return {"children": [student_snapshot(c) for c in children], "notices": Notice.objects.visible_to(user)[:4]}


def teacher_home(user):
    slots, today = slots_for_teacher(user.teacher), timezone.localdate()
    students = Student.objects.taught_by(user.teacher)
    return {
        "classes": on_day(slots, today),
        "student_count": students.count(),
        "newest": students.select_related("class_level", "batch").order_by("-joined_on", "-pk")[:5],
        "to_review": Homework.objects.filter(
            teacher=user.teacher, submissions__isnull=False, submissions__is_checked=False
        ).distinct(),
        "notices": Notice.objects.visible_to(user)[:4],
    }


def manager_home(user):
    today = timezone.localdate()
    return {
        "counts": menu_counts(user),
        "student_count": Student.objects.active().count(),
        "teacher_count": Teacher.objects.filter(is_approved=True).count(),
        "extra_care_count": Student.objects.active().filter(needs_extra_care=True).count(),
        "today_attendance": attendance_summary(Attendance.objects.filter(date=today)),
        "money": month_summary(today),
        "due": total_due(),
        "classes": on_day(RoutineSlot.objects.select_related("batch", "class_level", "subject", "teacher"), today),
        "batches": [
            {"batch": b, "left": b.seats_left()}
            for b in Batch.objects.filter(is_active=True).select_related("shift")
        ],
        "enquiries": Enquiry.objects.select_related("class_level").filter(
            status__in=[Enquiry.Status.NEW, Enquiry.Status.TRIAL]
        )[:6],
    }


HOMES = {
    CustomUser.Role.STUDENT: ("dashboard/student_home.html", student_home),
    CustomUser.Role.GUARDIAN: ("dashboard/guardian_home.html", guardian_home),
    CustomUser.Role.TEACHER: ("dashboard/teacher_home.html", teacher_home),
}


class HomeView(ApprovedUserMixin, TemplateView):
    def get_home(self):
        user = self.request.user
        return ("dashboard/manager_home.html", manager_home) if user.is_manager else HOMES[user.role]

    def get_template_names(self):
        return [self.get_home()[0]]

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            today=timezone.localdate(), **self.get_home()[1](self.request.user), **kwargs
        )


# --- One student -------------------------------------------------------------------
class StudentOverviewView(StudentScopedMixin, TemplateView):
    template_name = "dashboard/student_overview.html"
    active_tab = "overview"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        snap = student_snapshot(self.student)
        return {**context, **snap, "snap": snap}


class IdCardView(StudentScopedMixin, TemplateView):
    template_name = "dashboard/id_card.html"
    active_tab = "card"


# --- Office ------------------------------------------------------------------------
class ApprovalsView(ManagerRequiredMixin, TemplateView):
    template_name = "dashboard/approvals.html"

    def get_context_data(self, **kwargs):
        people = pending_people()
        return super().get_context_data(
            students=[
                {"student": s, "form": StudentApprovalForm(instance=s, prefix=f"s{s.pk}")} for s in people["students"]
            ],
            teachers=people["teachers"], guardians=people["guardians"], **kwargs,
        )


class ApproveView(ManagerRequiredMixin, View):
    http_method_names = ["post"]
    models = {"student": Student, "teacher": Teacher, "guardian": Guardian}

    def post(self, request, kind, pk):
        person = get_object_or_404(self.models[kind], pk=pk, is_approved=False)
        if kind == "student":
            form = StudentApprovalForm(request.POST, instance=person, prefix=f"s{pk}")
            if not form.is_valid():
                messages.error(request, " ".join(e for errors in form.errors.values() for e in errors))
                return redirect("dashboard:approvals")
            person = form.save(commit=False)
            person.joined_on = timezone.localdate()
        person.is_approved = True
        person.save()
        if kind == "student":
            create_admission_invoice(person)
        messages.success(request, f"{person} অনুমোদিত হয়েছে।")
        return redirect("dashboard:approvals")


class AdmitView(ManagerRequiredMixin, FormView):
    """Desk admission, optionally started from a website enquiry."""

    template_name = "dashboard/admit.html"
    form_class = StudentAdmissionForm

    def dispatch(self, request, *args, **kwargs):
        self.enquiry = get_object_or_404(Enquiry, pk=kwargs["pk"]) if "pk" in kwargs else None
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = {"joined_on": timezone.localdate()}
        if self.enquiry:
            initial.update(
                name=self.enquiry.name, guardian_phone=self.enquiry.phone, class_level=self.enquiry.class_level
            )
        return initial

    def form_valid(self, form):
        student, password = admit_student(form, form.cleaned_data["login_email"], form.login_phone)
        create_admission_invoice(student)
        if self.enquiry:
            self.enquiry.status = Enquiry.Status.ADMITTED
            self.enquiry.save(update_fields=["status", "updated_at"])
        messages.success(
            self.request,
            f"{student} ভর্তি হয়েছে। লগইন: {form.cleaned_data['login_email'] or form.login_phone}, "
            f"পাসওয়ার্ড: {password}। এখনই লিখে দিন, পরে আর দেখা যাবে না।",
        )
        return redirect("dashboard:id_card", student.pk)


class ResetPasswordView(ManagerRequiredMixin, TemplateView):
    template_name = "dashboard/reset_password.html"
    model = None

    def get_person(self):
        return get_object_or_404(self.model.objects.select_related("user"), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        return super().get_context_data(person=self.get_person(), **kwargs)

    def post(self, request, *args, **kwargs):
        # Shown on this response only; never stored or put in a URL.
        password = reset_password(self.get_person().user)
        return self.render_to_response(self.get_context_data(password=password))


class LeavesView(ManagerRequiredMixin, ListView):
    template_name = "dashboard/leaves.html"
    context_object_name = "leaves"
    paginate_by = 20
    queryset = LeaveApplication.objects.select_related("teacher")


class FeedbackModerationView(ManagerRequiredMixin, ListView):
    template_name = "dashboard/feedback.html"
    context_object_name = "feedback_list"
    paginate_by = 20
    queryset = Feedback.objects.select_related("student")

    def post(self, request, *args, **kwargs):
        feedback = get_object_or_404(Feedback, pk=request.POST.get("id"), may_publish=True)
        feedback.is_published = not feedback.is_published
        feedback.save(update_fields=["is_published", "updated_at"])
        messages.success(request, "ওয়েবসাইটে দেখানো হচ্ছে।" if feedback.is_published else "ওয়েবসাইট থেকে সরানো হয়েছে।")
        return redirect("dashboard:feedback")


class SiteSettingsView(ManagerRequiredMixin, UpdateView):
    template_name = "crud/form.html"
    form_class = SiteSettingsForm
    success_url = reverse_lazy("dashboard:site_settings")
    extra_context = {"title": "ওয়েবসাইটের মূল তথ্য"}

    def get_object(self, queryset=None):
        return SiteSettings.load()

    def form_valid(self, form):
        messages.success(self.request, "ওয়েবসাইটের তথ্য সংরক্ষণ হয়েছে।")
        return super().form_valid(form)
