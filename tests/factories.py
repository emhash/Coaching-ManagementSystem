from datetime import time
from itertools import count

from apps.academics.models import Batch, ClassLevel, RoutineSlot, Shift, Subject
from apps.users.models import CustomUser, Guardian, Student, Teacher

_numbers = count(1)
PASSWORD = "Test-pass-91"


def user(role, **kwargs):
    n = next(_numbers)
    kwargs.setdefault("phone_number", f"0171{n:07d}")
    return CustomUser.objects.create_user(f"u{n}@example.com", PASSWORD, role=role, **kwargs)


def manager():
    return user("manager")


def teacher(**kwargs):
    kwargs = {"name": "Teacher", "is_approved": True, "profile_completed": True, **kwargs}
    return Teacher.objects.create(user=user("teacher"), **kwargs)


def student(level, batch, subjects=(), **kwargs):
    kwargs = {"name": f"Student {next(_numbers)}", "guardian_phone": "01811111111", "is_approved": True,
              "profile_completed": True, **kwargs}
    row = Student.objects.create(user=user("student"), class_level=level, batch=batch, **kwargs)
    row.subjects.set(subjects)
    return row


def guardian(*children, **kwargs):
    kwargs = {"name": "Guardian", "is_approved": True, "profile_completed": True, **kwargs}
    row = Guardian.objects.create(user=user("guardian"), **kwargs)
    row.children.set(children)
    return row


class School:
    """Two overlapping subject names, one class, two batches: enough for most rules."""

    def __init__(self):
        self.math = Subject.objects.create(name="গণিত")
        self.higher_math = Subject.objects.create(name="উচ্চতর গণিত")
        self.level = ClassLevel.objects.create(name="নবম", group="science", monthly_fee=1000, admission_fee=300)
        self.level.subjects.set([self.math, self.higher_math])
        self.shift = Shift.objects.create(name="সকাল")
        self.batch = Batch.objects.create(name="A", shift=self.shift, capacity=2)
        self.other_batch = Batch.objects.create(name="B", shift=self.shift)
        self.teacher = teacher()
        self.slot = self.add_slot(self.teacher, self.math, time(9), time(10))

    def add_slot(self, teacher, subject, start, end, batch=None, days=()):
        return RoutineSlot.objects.create(
            batch=batch or self.batch, class_level=self.level, subject=subject, teacher=teacher,
            start_time=start, end_time=end, days=list(days),
        )
