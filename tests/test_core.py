from datetime import time
from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.academics.schedule import slots_clash
from apps.core.exports import csv_response
from apps.core.templatetags.ui import money, number
from apps.core.text import bn_clock, normalize_bd_phone, to_bn_digits
from apps.exams.grading import gpa, grade, rank
from apps.quizzes.services import score_answers


class TextTests(SimpleTestCase):
    def test_phone(self):
        for raw in ("+880 1521-225198", "01521225198", "০১৫২১২২৫১৯৮", "8801521225198"):
            self.assertEqual(normalize_bd_phone(raw), "01521225198")
        for raw in ("", None, "12345", "01221225198", "015212251980"):
            self.assertIsNone(normalize_bd_phone(raw))

    def test_display(self):
        self.assertEqual(to_bn_digits(2026), "২০২৬")
        self.assertEqual(money(150000), "৳১,৫০,০০০")
        self.assertEqual(money("999.50"), "৳৯৯৯.৫০")
        self.assertEqual(number("45.00"), "৪৫")
        self.assertEqual(bn_clock(time(16, 30)), "বিকাল ৪:৩০")

    def test_csv_neutralises_formulas(self):
        body = csv_response("x", ["a"], [["=1+1"], ["ok"]]).content.decode()
        self.assertIn("'=1+1", body)


class GradingTests(SimpleTestCase):
    def test_board_scale(self):
        expected = {80: "A+", 79: "A", 60: "A-", 50: "B", 40: "C", 33: "D", 32: "F", 0: "F"}
        for score, letter in expected.items():
            self.assertEqual(grade(score, 100)[0], letter, score)
        self.assertEqual(grade(24, 30)[0], "A+")

    def test_one_fail_fails_all(self):
        self.assertEqual(gpa([5, 5, 0]), 0)
        self.assertEqual(str(gpa([5, 4, 4])), "4.33")

    def test_rank_ties(self):
        self.assertEqual(rank({"a": 9, "b": 7, "c": 7, "d": 5}), {"a": 1, "b": 2, "c": 2, "d": 4})


class ScheduleTests(SimpleTestCase):
    def slot(self, start, end, days=()):
        return SimpleNamespace(start_time=time(start), end_time=time(end), days=days)

    def test_clash(self):
        self.assertTrue(slots_clash(self.slot(9, 11), self.slot(10, 12)))
        self.assertFalse(slots_clash(self.slot(9, 10), self.slot(10, 11)))
        self.assertFalse(slots_clash(self.slot(9, 10, [5]), self.slot(9, 10, [6])))
        self.assertTrue(slots_clash(self.slot(9, 10, [5]), self.slot(9, 10)))


class QuizScoringTests(SimpleTestCase):
    def test_negative_marking_never_goes_below_zero(self):
        questions = [(1, 2, 11), (2, 1, 21)]
        self.assertEqual(score_answers(questions, {1: 11, 2: 22}, 0.5), 1.5)
        self.assertEqual(score_answers(questions, {1: 12, 2: 22}, 1), 0)
        self.assertEqual(score_answers(questions, {}), 0)
