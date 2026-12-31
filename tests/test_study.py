from datetime import timedelta

from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from attendance.models import Attendance
from users.models import Answer, Batch, CreateExam, MakeBatch, MarksOfStudent, Question, QuizAttempt, QuizCategory

from .base import SchoolCase


class RuleTests(SchoolCase):
    def test_seats(self):
        inside = self.make_student(self.math, batch=self.other_batch)
        inside.full_clean(exclude=["user", "s_phone"])
        self.assertEqual(self.other_batch.total_available_seats, 0)
        self.student.batch = self.other_batch
        with self.assertRaises(ValidationError):
            self.student.clean()
        inside.is_active = False
        inside.save()
        self.student.clean()

    def test_deleting_a_batch_keeps_its_students(self):
        Batch.objects.get(pk=self.batch.pk).delete()
        self.student.refresh_from_db()
        self.assertIsNone(self.student.batch)

    def test_routine_clash(self):
        def slot(teacher, batch, start, end):
            from datetime import time
            return MakeBatch(batch=batch, class_name=self.level, subject=self.math, teacher=teacher, days=[],
                             start_class=time(start), end_class=time(end))
        with self.assertRaises(ValidationError):
            slot(self.teacher, self.other_batch, 9, 10).clean()
        with self.assertRaises(ValidationError):
            slot(self.teacher2, self.batch, 9, 10).clean()
        slot(self.teacher, self.batch, 10, 11).clean()

    def test_attendance_can_be_corrected_but_not_for_tomorrow(self):
        self.client.force_login(self.teacher.user)
        today = timezone.localdate()
        url = reverse("teacher_dashb", args=["attendance"]) + f"?batch={self.batch.pk}&date="
        for status in ("absent", "late"):
            self.client.post(f"{url}{today}", {f"s{self.student.pk}": status})
        self.assertEqual(Attendance.objects.get().status, "late")
        self.assertEqual(self.client.get(f"{url}{today + timedelta(days=3)}").context["day"], today)
        self.assertEqual(self.client.get(f"{url}2026-99-99").status_code, 200)


class MarkTests(SchoolCase):
    def setUp(self):
        self.exam = CreateExam.objects.create(exam_name="Weekly", out_of=30)
        self.client.force_login(self.teacher.user)

    def post(self, value, subject=None):
        url = reverse("add_mark4", args=[self.shift.pk, self.level.pk, (subject or self.math).pk, self.exam.pk])
        return self.client.post(url, {f"m{self.student.pk}": value})

    def test_marks(self):
        self.post("31")
        self.assertFalse(MarksOfStudent.objects.exists())
        self.post("25")
        self.assertEqual(MarksOfStudent.objects.get().the_grade, "A+")
        self.post("")
        self.assertFalse(MarksOfStudent.objects.exists())
        self.assertEqual(self.post("20", self.higher).status_code, 404)

    def test_result_is_hidden_until_published_and_then_locked(self):
        self.post("20")
        self.client.force_login(self.student.user)
        url = reverse("student_dashb", args=["mark"]) + f"?exam_id={self.exam.pk}"
        self.assertIsNone(self.client.get(url).context["result"])
        self.exam.is_published = True
        self.exam.save()
        self.assertEqual(self.client.get(url).context["result"]["position"], 1)
        self.client.force_login(self.teacher.user)
        self.assertEqual(self.post("30").status_code, 404)


class QuizTests(SchoolCase):
    def setUp(self):
        now = timezone.now()
        self.quiz = QuizCategory.objects.create(
            name="Q", teacher=self.teacher, class_name=self.level, subject=self.math, duration=10,
            start_from=now - timedelta(minutes=5), end_at=now + timedelta(hours=1),
        )
        self.question = Question.objects.create(category=self.quiz, ques_name="2+2", mark=2)
        self.wrong = Answer.objects.create(qustion=self.question, answer="3")
        self.right = Answer.objects.create(qustion=self.question, answer="4", is_correct=True)
        self.url = reverse("take_quiz", args=[self.quiz.pk])
        self.client.force_login(self.student.user)

    def answer(self, answer):
        return self.client.post(self.url, {f"q_{self.question.pk}": answer.pk})

    def test_only_the_first_answer_counts(self):
        self.client.post(self.url, {"start": "1"})
        self.answer(self.right)
        self.answer(self.wrong)
        self.assertEqual(QuizAttempt.objects.get().score, 2)
        result = self.client.get(reverse("quiz_result", args=[self.quiz.pk]))
        self.assertFalse(result.context["show_answers"])  # others are still writing

    def test_late_answers_do_not_count(self):
        self.client.post(self.url, {"start": "1"})
        QuizAttempt.objects.update(created_at=timezone.now() - timedelta(minutes=20))
        self.answer(self.right)
        self.assertEqual(QuizAttempt.objects.get().score, 0)

    def test_closed_or_not_mine(self):
        self.client.force_login(self.classmate.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        QuizCategory.objects.update(end_at=timezone.now())
        self.client.force_login(self.student.user)
        self.client.post(self.url, {"start": "1"})
        self.assertFalse(QuizAttempt.objects.exists())

    def test_teacher_makes_question_then_it_locks(self):
        url = reverse("make_question", args=[self.quiz.pk])
        data = {"ques_name": "1+1", "mark": 3, "answer_0": "2", "answer_1": "5", "correct_answer": 0}
        self.client.force_login(self.teacher.user)
        self.client.post(url, data)
        question = Question.objects.get(ques_name="1+1")
        self.assertEqual((question.mark, question.how_many_answer_for_this_ques), (3, 2))
        QuizAttempt.objects.create(quiz=self.quiz, student=self.student)
        self.client.post(reverse("delete_question", args=[question.pk]))
        self.assertTrue(Question.objects.filter(pk=question.pk).exists())
