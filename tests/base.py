from datetime import time
from itertools import count

from django.test import TestCase

from users.models import (
    Batch,
    ClassWithSubject,
    CustomUser,
    Guardian,
    MakeBatch,
    Shift,
    Student,
    Subjects,
    Teacher,
)

numbers = count(1)
PASSWORD = "Test-pass-91"


def make_user(role, **extra):
    n = next(numbers)
    extra.setdefault("phone_number", f"0171{n:07d}")
    return CustomUser.objects.create_user(f"u{n}@example.com", PASSWORD, role=role, **extra)


class SchoolCase(TestCase):
    """One class, one batch, two teachers and two subjects whose names contain each other."""

    @classmethod
    def setUpTestData(cls):
        cls.math = Subjects.objects.create(name="গনিত")
        cls.higher = Subjects.objects.create(name="উচ্চতর গনিত")
        cls.level = ClassWithSubject.objects.create(s_class="নবম(বিজ্ঞান)", monthly_fee=1000, admission_fee=300)
        cls.level.subjects.set([cls.math, cls.higher])
        cls.shift = Shift.objects.create(shift_name="সকাল")
        cls.batch = Batch.objects.create(shift=cls.shift, batch_name="A", max_seat=5)
        cls.other_batch = Batch.objects.create(shift=cls.shift, batch_name="B", max_seat=1)
        cls.teacher, cls.teacher2 = cls.make_teacher(), cls.make_teacher()
        cls.slot = cls.make_slot(cls.teacher, cls.math, 9, 10)
        cls.make_slot(cls.teacher2, cls.higher, 11, 12)
        cls.student, cls.classmate = cls.make_student(cls.math), cls.make_student(cls.higher)
        cls.guardian = Guardian.objects.create(
            user=make_user("guardian"), g_name="G", basic_step_of_reg=True, g_approval=True
        )
        cls.guardian.children.add(cls.student)
        cls.admin = CustomUser.objects.create_superuser("admin@example.com", PASSWORD, phone_number="")

    @classmethod
    def make_teacher(cls, **extra):
        return Teacher.objects.create(
            user=make_user("teacher"), **{"t_name": "T", "basic_step_of_reg": True, "t_approval": True, **extra}
        )

    @classmethod
    def make_slot(cls, teacher, subject, start, end, batch=None):
        return MakeBatch.objects.create(
            batch=batch or cls.batch, class_name=cls.level, subject=subject, teacher=teacher,
            start_class=time(start), end_class=time(end),
        )

    @classmethod
    def make_student(cls, *subjects, batch=None, **extra):
        student = Student.objects.create(user=make_user("student"), **{
            "s_name": f"S{next(numbers)}", "class_subjects": cls.level, "batch": batch or cls.batch,
            "guardian_phone": "01811111111", "basic_step_of_reg": True, "choose_subjects": True, "s_approval": True,
            **extra,
        })
        student.your_subjects.set(subjects)
        return student

    def status(self, who, url):
        self.client.force_login(getattr(who, "user", who))
        return self.client.get(url).status_code
