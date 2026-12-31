from datetime import time

from django.test import SimpleTestCase

from core.grading import gpa, grade, rank
from core.html import clean_html
from core.templatetags.ui import money, number
from core.text import bn_clock, normalize_bd_phone


class HelperTests(SimpleTestCase):
    def test_phone(self):
        for raw in ("+880 1521-225198", "01521225198", "০১৫২১২২৫১৯৮"):
            self.assertEqual(normalize_bd_phone(raw), "01521225198")
        self.assertIsNone(normalize_bd_phone("12345"))

    def test_grades(self):
        for score, letter in {80: "A+", 79: "A", 50: "B", 40: "C", 33: "D", 32: "F"}.items():
            self.assertEqual(grade(score, 100)[0], letter)
        self.assertEqual(gpa([5, 5, 0]), 0)
        self.assertEqual(rank({"a": 9, "b": 7, "c": 7, "d": 5}), {"a": 1, "b": 2, "c": 2, "d": 4})

    def test_display(self):
        self.assertEqual(money(150000), "৳১,৫০,০০০")
        self.assertEqual(number("45.00"), "৪৫")
        self.assertEqual(bn_clock(time(16, 30)), "বিকাল ৪:৩০")

    def test_editor_text_is_cleaned(self):
        dirty = '<p onclick="x()">hi<script>alert(1)</script><a href="javascript:x()">a</a></p>'
        clean = clean_html(dirty)
        for bad in ("script", "onclick", "javascript"):
            self.assertNotIn(bad, clean)
