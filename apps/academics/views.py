from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import DetailView, TemplateView, View

from apps.core.crud import Column, Crud, RowAction
from apps.core.views import private_file
from apps.users.mixins import ApprovedUserMixin, StudentScopedMixin, TeacherRequiredMixin
from apps.users.models import Student
from apps.users.policies import require, visible_students

from .forms import HomeworkForm, HomeworkSubmissionForm, StudyNoteForm, SubmissionReviewForm
from .models import Homework, HomeworkSubmission, StudyNote
from .selectors import slots_for_student, slots_for_teacher


# --- Teacher -------------------------------------------------------------------
class TeacherMaterialCrud(Crud):
    """Shared by every kind of teaching material; also used by quizzes."""

    access_mixin = TeacherRequiredMixin
    namespace = "academics"
    search_fields = ["title", "subject__name"]
    scope_columns = [
        Column("শিরোনাম", "title"),
        Column("শ্রেণি", "class_level"),
        Column("ব্যাচ", lambda row: row.batch.name if row.batch else "সব ব্যাচ"),
        Column("বিষয়", "subject"),
    ]

    @classmethod
    def get_queryset(cls, request):
        return cls.model.objects.by_teacher(request.user.teacher)

    @classmethod
    def get_form_kwargs(cls, request):
        return {"teacher": request.user.teacher}

    @classmethod
    def before_save(cls, request, instance):
        instance.teacher = request.user.teacher


class StudyNoteCrud(TeacherMaterialCrud):
    model = StudyNote
    form_class = StudyNoteForm
    route = "my-notes"
    columns = [*TeacherMaterialCrud.scope_columns, Column("দেওয়া হয়েছে", "created_at", "date")]
    row_actions = [RowAction("ডাউনলোড", "academics:note_download", "download")]
    empty_text = "এখনো কোনো শিট দেননি। প্রথম শিটটি আপলোড করুন।"


class HomeworkCrud(TeacherMaterialCrud):
    model = Homework
    form_class = HomeworkForm
    route = "my-homework"
    columns = [
        *TeacherMaterialCrud.scope_columns,
        Column("শেষ তারিখ", "due_date", "date"),
        Column("জমা", lambda row: row.submissions.count()),
    ]
    row_actions = [RowAction("জমা দেখুন", "academics:homework_submissions", "list-checks")]
    empty_text = "এখনো কোনো বাড়ির কাজ দেননি।"


class TeacherRoutineView(TeacherRequiredMixin, TemplateView):
    template_name = "academics/teacher_routine.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(slots=slots_for_teacher(self.teacher), **kwargs)


class TeacherStudentsView(TeacherRequiredMixin, TemplateView):
    template_name = "academics/teacher_students.html"

    def get_context_data(self, **kwargs):
        students = Student.objects.taught_by(self.teacher).select_related("class_level", "batch")
        return super().get_context_data(students=students, **kwargs)


class HomeworkSubmissionsView(TeacherRequiredMixin, DetailView):
    template_name = "academics/homework_submissions.html"
    context_object_name = "homework"

    def get_queryset(self):
        return Homework.objects.by_teacher(self.teacher)

    def get_context_data(self, **kwargs):
        submissions = self.object.submissions.select_related("student")
        expected = Student.objects.taught_by(self.teacher).filter(
            class_level=self.object.class_level, subjects=self.object.subject
        )
        if self.object.batch:
            expected = expected.filter(batch=self.object.batch)
        missing = expected.exclude(pk__in=submissions.values("student"))
        return super().get_context_data(submissions=submissions, missing=missing, **kwargs)


class SubmissionReviewView(TeacherRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        submission = get_object_or_404(HomeworkSubmission, pk=pk, homework__teacher=self.teacher)
        form = SubmissionReviewForm(request.POST, instance=submission)
        if form.is_valid():
            form.instance.is_checked = True
            form.save()
            messages.success(request, f"{submission.student} এর কাজ দেখা হয়েছে।")
        return redirect("academics:homework_submissions", submission.homework_id)


# --- About one student ---------------------------------------------------------
class StudentRoutineView(StudentScopedMixin, TemplateView):
    template_name = "academics/student_routine.html"
    active_tab = "routine"

    def get_context_data(self, **kwargs):
        return super().get_context_data(slots=slots_for_student(self.student), **kwargs)


class StudentNotesView(StudentScopedMixin, TemplateView):
    template_name = "academics/student_notes.html"
    active_tab = "notes"

    def get_context_data(self, **kwargs):
        return super().get_context_data(notes=StudyNote.objects.for_student(self.student), **kwargs)


class StudentHomeworkView(StudentScopedMixin, TemplateView):
    template_name = "academics/student_homework.html"
    active_tab = "homework"

    def get_context_data(self, **kwargs):
        done = {s.homework_id: s for s in self.student.submissions.all()}
        items = [{"homework": hw, "submission": done.get(hw.pk)} for hw in Homework.objects.for_student(self.student)]
        return super().get_context_data(items=items, **kwargs)


class HomeworkDetailView(StudentScopedMixin, TemplateView):
    template_name = "academics/homework_detail.html"
    active_tab = "homework"

    def get_homework(self):
        return get_object_or_404(Homework.objects.for_student(self.student), pk=self.kwargs["homework_pk"])

    def get_context_data(self, **kwargs):
        homework = kwargs.pop("homework", None) or self.get_homework()
        submission = self.student.submissions.filter(homework=homework).first()
        can_submit = (
            self.request.user == self.student.user and homework.is_open and not (submission and submission.is_checked)
        )
        kwargs.setdefault("form", HomeworkSubmissionForm(instance=submission) if can_submit else None)
        return super().get_context_data(homework=homework, submission=submission, can_submit=can_submit, **kwargs)

    def post(self, request, *args, **kwargs):
        homework = self.get_homework()
        submission = self.student.submissions.filter(homework=homework).first()
        require(request.user == self.student.user)
        if not homework.is_open or (submission and submission.is_checked):
            messages.error(request, "এই কাজ জমা দেওয়ার সময় শেষ।")
            return redirect(request.path)
        form = HomeworkSubmissionForm(
            request.POST, request.FILES,
            instance=submission or HomeworkSubmission(homework=homework, student=self.student),
        )
        if form.is_valid():
            form.save()
            messages.success(request, "বাড়ির কাজ জমা হয়েছে।")
            return redirect(request.path)
        return self.render_to_response(self.get_context_data(homework=homework, form=form))


# --- Protected files -------------------------------------------------------------
class NoteDownloadView(ApprovedUserMixin, View):
    def get(self, request, pk):
        note = get_object_or_404(StudyNote, pk=pk)
        user = request.user
        allowed = user.is_manager or (note.teacher_id and note.teacher.user_id == user.pk)
        if not allowed:
            allowed = user.role != user.Role.TEACHER and any(
                StudyNote.objects.for_student(s).filter(pk=pk).exists() for s in visible_students(user)
            )
        require(allowed)
        return private_file(note.file)


class SubmissionDownloadView(ApprovedUserMixin, View):
    def get(self, request, pk):
        submission = get_object_or_404(HomeworkSubmission, pk=pk)
        user = request.user
        teacher = submission.homework.teacher
        if user.role == user.Role.TEACHER and not user.is_manager:
            require(teacher and teacher.user_id == user.pk)
        else:
            require(visible_students(user).filter(pk=submission.student_id).exists())
        return private_file(submission.file)
