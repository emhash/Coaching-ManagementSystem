from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.generic import FormView, TemplateView, View

from apps.academics.views import TeacherMaterialCrud
from apps.core.crud import Column, RowAction
from apps.users.mixins import StudentRequiredMixin, StudentScopedMixin, TeacherRequiredMixin

from .forms import QuestionForm, QuizForm
from .models import Question, Quiz, QuizAttempt
from .services import QuizError, add_question, start_attempt, submit_attempt


class QuizCrud(TeacherMaterialCrud):
    model = Quiz
    form_class = QuizForm
    namespace = "quizzes"
    route = "my-quizzes"
    columns = [
        *TeacherMaterialCrud.scope_columns,
        Column("শুরু", "starts_at", "datetime"),
        Column("অবস্থা", lambda q: ("good", "প্রকাশিত") if q.is_published else ("wait", "খসড়া"), "badge"),
    ]
    row_actions = [
        RowAction("প্রশ্ন", "quizzes:questions", "list-checks"),
        RowAction("ফল", "quizzes:attempts", "trophy"),
    ]
    empty_text = "এখনো কোনো কুইজ নেই। কুইজ তৈরি করে তারপর প্রশ্ন যোগ করুন।"

    @classmethod
    def success_url(cls, instance):
        return reverse("quizzes:questions", args=[instance.pk])


class OwnQuizMixin(TeacherRequiredMixin):
    def get_quiz(self):
        return get_object_or_404(Quiz.objects.by_teacher(self.teacher), pk=self.kwargs["pk"])


class QuestionsView(OwnQuizMixin, FormView):
    template_name = "quizzes/questions.html"
    form_class = QuestionForm

    def form_valid(self, form):
        quiz, data = self.get_quiz(), form.cleaned_data
        if quiz.is_locked:
            messages.error(self.request, "শিক্ষার্থীরা অংশ নিয়েছে, তাই প্রশ্ন আর বদলানো যাবে না।")
        else:
            add_question(quiz, data["text"], data["marks"], data["options"], data["correct"])
            messages.success(self.request, "প্রশ্ন যোগ হয়েছে।")
        return redirect("quizzes:questions", quiz.pk)

    def get_context_data(self, **kwargs):
        quiz = self.get_quiz()
        return super().get_context_data(
            quiz=quiz, questions=quiz.questions.prefetch_related("choices"), **kwargs
        )


class QuestionDeleteView(TeacherRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        question = get_object_or_404(Question, pk=pk, quiz__teacher=self.teacher)
        if question.quiz.is_locked:
            messages.error(request, "শিক্ষার্থীরা অংশ নিয়েছে, তাই প্রশ্ন আর মোছা যাবে না।")
        else:
            question.delete()
            messages.success(request, "প্রশ্ন মুছে ফেলা হয়েছে।")
        return redirect("quizzes:questions", question.quiz_id)


class QuizPublishView(OwnQuizMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        quiz = self.get_quiz()
        if not quiz.is_published and not quiz.questions.exists():
            messages.error(request, "প্রকাশের আগে অন্তত একটি প্রশ্ন যোগ করুন।")
        else:
            quiz.is_published = not quiz.is_published
            quiz.save(update_fields=["is_published", "updated_at"])
            messages.success(request, "কুইজ প্রকাশ হয়েছে।" if quiz.is_published else "কুইজ খসড়ায় ফিরেছে।")
        return redirect("quizzes:questions", quiz.pk)


class QuizAttemptsView(OwnQuizMixin, TemplateView):
    template_name = "quizzes/attempts.html"

    def get_context_data(self, **kwargs):
        quiz = self.get_quiz()
        return super().get_context_data(
            quiz=quiz, attempts=quiz.attempts.filter(submitted_at__isnull=False).select_related("student"), **kwargs
        )


# --- Student ---------------------------------------------------------------------
class StudentQuizListView(StudentScopedMixin, TemplateView):
    template_name = "quizzes/student_list.html"
    active_tab = "quizzes"

    def get_context_data(self, **kwargs):
        attempts = {a.quiz_id: a for a in self.student.quiz_attempts.all()}
        quizzes = Quiz.objects.for_student(self.student).prefetch_related("questions")
        return super().get_context_data(
            items=[{"quiz": quiz, "attempt": attempts.get(quiz.pk)} for quiz in quizzes], **kwargs
        )


class TakeQuizView(StudentRequiredMixin, TemplateView):
    template_name = "quizzes/take.html"

    def get_quiz(self):
        return get_object_or_404(Quiz.objects.for_student(self.student), pk=self.kwargs["pk"])

    def get(self, request, *args, **kwargs):
        self.quiz = self.get_quiz()
        self.attempt = QuizAttempt.objects.filter(quiz=self.quiz, student=self.student).first()
        if self.attempt is None:
            if not self.quiz.is_open:
                messages.error(request, "এই কুইজ এখন খোলা নেই।")
                return redirect("quizzes:student_list", self.student.pk)
            return super().get(request, *args, **kwargs)  # intro page with the start button
        if self.attempt.submitted_at is None and self.attempt.is_overdue:
            submit_attempt(self.attempt, {})
        if self.attempt.submitted_at or self.attempt.is_overdue:
            return redirect("quizzes:result", self.quiz.pk)
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        quiz = self.get_quiz()
        try:
            attempt = start_attempt(quiz, self.student)
            if "start" in request.POST:
                return redirect("quizzes:take", quiz.pk)
            posted = {
                int(k[1:]): int(v) for k, v in request.POST.items() if k[:1] == "q" and k[1:].isdigit() and v.isdigit()
            }
            _, late = submit_attempt(attempt, posted)
            if late:
                messages.error(request, "সময় শেষ হওয়ার পরে জমা হয়েছে, তাই উত্তরগুলো ধরা হয়নি।")
        except QuizError as error:
            messages.error(request, str(error))
        return redirect("quizzes:result", quiz.pk)

    def get_context_data(self, **kwargs):
        seconds = 0
        if self.attempt:
            seconds = max(0, int((self.attempt.deadline - timezone.now()).total_seconds()))
        return super().get_context_data(
            quiz=self.quiz, attempt=self.attempt, seconds=seconds,
            questions=self.quiz.questions.prefetch_related("choices"), **kwargs,
        )


class QuizResultView(StudentRequiredMixin, TemplateView):
    template_name = "quizzes/result.html"

    def get(self, request, *args, **kwargs):
        self.attempt = QuizAttempt.objects.filter(
            quiz=kwargs["pk"], student=self.student, submitted_at__isnull=False
        ).select_related("quiz").first()
        if self.attempt is None:
            return redirect("quizzes:student_list", self.student.pk)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        quiz = self.attempt.quiz
        chosen = dict(self.attempt.answers.values_list("question", "choice"))
        # With an end time, answers stay hidden until then: classmates may still be writing.
        show_answers = quiz.ends_at is None or quiz.has_ended
        review = [
            {"question": q, "chosen": chosen.get(q.pk)} for q in quiz.questions.prefetch_related("choices")
        ] if show_answers else []
        return super().get_context_data(
            quiz=quiz, attempt=self.attempt, review=review, show_answers=show_answers, **kwargs
        )
