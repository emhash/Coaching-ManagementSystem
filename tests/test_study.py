from datetime import time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.academics.models import RoutineSlot
from apps.attendance.models import Attendance
from apps.exams.models import Exam, Mark
from apps.exams.services import report_card
from apps.quizzes.models import Quiz, QuizAttempt
from apps.quizzes.services import add_question

from . import factories as f


class RoutineTests(TestCase):
    def test_teacher_and_batch_clash(self):
        s = f.School()

        def check(teacher, batch, start, end, days=()):
            RoutineSlot(batch=batch, class_level=s.level, subject=s.math, teacher=teacher, days=list(days),
                        start_time=time(start), end_time=time(end)).full_clean()

        with self.assertRaises(ValidationError):
            check(s.teacher, s.other_batch, 9, 10)
        with self.assertRaises(ValidationError):
            check(f.teacher(), s.batch, 9, 10)
        check(f.teacher(), s.other_batch, 9, 10)
        check(s.teacher, s.batch, 10, 11)


class AttendanceTests(TestCase):
    def test_register_can_be_corrected(self):
        s = f.School()
        student = f.student(s.level, s.batch, [s.math])
        today = timezone.localdate()
        url = reverse("attendance:register") + f"?date={today}&batch={s.batch.pk}"
        self.client.force_login(s.teacher.user)
        for status in ("absent", "late"):
            self.client.post(url, {f"s{student.pk}": status})
        self.assertEqual(Attendance.objects.get().status, "late")

    def test_no_future_register(self):
        s = f.School()
        f.student(s.level, s.batch, [s.math])
        self.client.force_login(s.teacher.user)
        day = timezone.localdate() + timedelta(days=1)
        response = self.client.get(reverse("attendance:register") + f"?date={day}&batch={s.batch.pk}")
        self.assertIsNone(response.context["register"])


class MarkTests(TestCase):
    def setUp(self):
        self.s = f.School()
        self.student = f.student(self.s.level, self.s.batch, [self.s.math])
        self.exam = Exam.objects.create(name="Weekly", out_of=30)
        self.client.force_login(self.s.teacher.user)

    def post(self, value, subject=None):
        group = f"{self.s.level.pk}-{self.s.batch.pk}-{(subject or self.s.math).pk}"
        url = reverse("exams:mark_sheet") + f"?exam={self.exam.pk}&group={group}"
        return self.client.post(url, {f"m{self.student.pk}": value})

    def test_marks(self):
        self.post("31")
        self.assertFalse(Mark.objects.exists())
        self.post("২৫")
        self.assertEqual(Mark.objects.get().score, 25)
        self.post("")
        self.assertFalse(Mark.objects.exists())

    def test_not_my_subject_and_published_exam(self):
        self.post("20", self.s.higher_math)
        self.exam.is_published = True
        self.exam.save()
        self.post("20")
        self.assertFalse(Mark.objects.exists())

    def test_results_hidden_until_published(self):
        self.post("20")
        self.client.force_login(self.student.user)
        url = reverse("exams:report_card", args=[self.student.pk, self.exam.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.exam.is_published = True
        self.exam.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(report_card(self.exam, self.student)["position"], 1)


class QuizTests(TestCase):
    def setUp(self):
        self.s = f.School()
        self.student = f.student(self.s.level, self.s.batch, [self.s.math])
        now = timezone.now()
        self.quiz = Quiz.objects.create(
            title="Q", teacher=self.s.teacher, class_level=self.s.level, subject=self.s.math, is_published=True,
            starts_at=now - timedelta(minutes=5), ends_at=now + timedelta(hours=1), duration_minutes=10,
        )
        self.q = add_question(self.quiz, "2+2", 2, ["3", "4"], 1)
        self.url = reverse("quizzes:take", args=[self.quiz.pk])
        self.client.force_login(self.student.user)

    def answer(self, index):
        return self.client.post(self.url, {f"q{self.q.pk}": self.q.choices.all()[index].pk})

    def test_full_run_once_only(self):
        self.client.post(self.url, {"start": "1"})
        self.answer(1)
        self.answer(0)
        attempt = QuizAttempt.objects.get()
        self.assertEqual(attempt.score, 2)
        page = self.client.get(reverse("quizzes:result", args=[self.quiz.pk]))
        self.assertFalse(page.context["show_answers"])  # others are still writing

    def test_late_answers_do_not_count(self):
        self.client.post(self.url, {"start": "1"})
        QuizAttempt.objects.update(started_at=timezone.now() - timedelta(minutes=20))
        self.answer(1)
        self.assertEqual(QuizAttempt.objects.get().score, 0)

    def test_closed_quiz_cannot_be_started(self):
        Quiz.objects.update(ends_at=timezone.now() - timedelta(minutes=1))
        self.client.post(self.url, {"start": "1"})
        self.assertFalse(QuizAttempt.objects.exists())

    def test_answers_are_not_in_the_page(self):
        self.client.post(self.url, {"start": "1"})
        self.assertNotContains(self.client.get(self.url), "data-correct")

    def test_questions_lock_after_first_attempt(self):
        self.client.post(self.url, {"start": "1"})
        self.client.force_login(self.s.teacher.user)
        self.client.post(reverse("quizzes:question_delete", args=[self.q.pk]))
        self.assertTrue(self.quiz.questions.exists())
        self.assertEqual(self.quiz.negative_mark, Decimal(0))
