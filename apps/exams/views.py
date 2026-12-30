from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView, View

from apps.academics.models import RoutineSlot
from apps.academics.selectors import slots_for_teacher
from apps.core.views import private_file
from apps.users.mixins import ApprovedUserMixin, ManagerRequiredMixin, Role, StudentScopedMixin
from apps.users.models import Student
from apps.users.policies import require, visible_students

from .forms import MarkSheetForm, MarkSheetSelectForm, MeritListForm
from .models import Exam, ExamSchedule
from .services import merit_list, published_results, report_card, save_marks, schedules_for


class MarkSheetView(ApprovedUserMixin, TemplateView):
    """GET ?exam=&group= opens the sheet, POST saves the whole class at once."""

    template_name = "exams/mark_sheet.html"
    roles = (Role.TEACHER, Role.MANAGER)

    def load(self, data=None):
        user, query = self.request.user, self.request.GET
        slots = (
            RoutineSlot.objects.select_related("batch", "class_level", "subject")
            if user.is_manager else slots_for_teacher(user.teacher)
        )
        self.sheet = None
        self.selector = MarkSheetSelectForm(query if "group" in query else None, slots=slots)
        if self.selector.is_valid():
            slot = self.selector.slot
            self.exam, self.subject = self.selector.cleaned_data["exam"], slot.subject
            students = Student.objects.active().filter(
                class_level=slot.class_level, batch=slot.batch, subjects=slot.subject
            )
            self.sheet = MarkSheetForm(data, exam=self.exam, subject=self.subject, students=students)

    def get(self, request, *args, **kwargs):
        self.load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.load(request.POST)
        if self.sheet is not None and self.sheet.is_valid():
            save_marks(self.exam, self.subject, self.sheet.scores(), request.user)
            messages.success(request, "নম্বর সংরক্ষণ হয়েছে।")
            return redirect(request.get_full_path())
        messages.error(request, "নম্বর সংরক্ষণ হয়নি। লাল চিহ্ন দেওয়া ঘরগুলো ঠিক করুন।")
        return self.render_to_response(self.get_context_data())

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            selector=self.selector, sheet=self.sheet, exam=getattr(self, "exam", None), **kwargs
        )


class MeritListView(ManagerRequiredMixin, TemplateView):
    template_name = "exams/merit_list.html"

    def get_context_data(self, **kwargs):
        form = MeritListForm(self.request.GET if "exam" in self.request.GET else None)
        rows = exam = None
        if form.is_valid():
            exam = form.cleaned_data["exam"]
            rows = merit_list(exam, form.cleaned_data["class_level"])
        return super().get_context_data(form=form, rows=rows, exam=exam, **kwargs)


class ExamPublishView(ManagerRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        exam = get_object_or_404(Exam, pk=pk)
        exam.is_published = not exam.is_published
        exam.save(update_fields=["is_published", "updated_at"])
        messages.success(request, f"{exam}: " + ("ফল প্রকাশ হয়েছে।" if exam.is_published else "ফল লুকানো হয়েছে।"))
        return redirect("dashboard:exam_list")


class StudentResultsView(StudentScopedMixin, TemplateView):
    template_name = "exams/student_results.html"
    active_tab = "results"

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            results=published_results(self.student), schedules=schedules_for(self.student), **kwargs
        )


class ReportCardView(StudentScopedMixin, TemplateView):
    template_name = "exams/report_card.html"
    active_tab = "results"

    def get_context_data(self, **kwargs):
        exams = Exam.objects.all() if self.request.user.is_manager else Exam.objects.filter(is_published=True)
        card = report_card(get_object_or_404(exams, pk=self.kwargs["exam_pk"]), self.student)
        if card is None:
            raise Http404
        return super().get_context_data(card=card, **kwargs)


class ScheduleDownloadView(ApprovedUserMixin, View):
    def get(self, request, pk):
        schedule = get_object_or_404(ExamSchedule, pk=pk)
        user = request.user
        if not user.is_manager and user.role != Role.TEACHER:
            require(any(schedules_for(s).filter(pk=pk).exists() for s in visible_students(user)))
        return private_file(schedule.file)
