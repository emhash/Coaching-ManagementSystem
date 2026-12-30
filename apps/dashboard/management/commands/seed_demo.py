import random
from datetime import time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import get_random_string

from apps.academics.models import Batch, ClassLevel, Homework, RoutineSlot, Shift, Subject
from apps.attendance.models import Attendance
from apps.communication.models import Feedback, Message, Notice
from apps.exams.models import Exam, Mark
from apps.finance.models import Expense, SalaryPayment
from apps.finance.services import create_admission_invoice, first_of_month, generate_monthly_invoices, record_payment
from apps.quizzes.models import Quiz
from apps.quizzes.services import add_question
from apps.users.models import CustomUser, Guardian, Student, Teacher
from apps.website.models import Enquiry

Role = CustomUser.Role
TEACHERS = [
    ("নমুনা শিক্ষক ক", "science", ["গণিত", "উচ্চতর গণিত"]),
    ("নমুনা শিক্ষক খ", "science", ["পদার্থবিজ্ঞান", "রসায়ন"]),
    ("নমুনা শিক্ষক গ", "commerce", ["হিসাববিজ্ঞান", "ইংরেজি"]),
]
STUDENTS = [
    "আরিফ হোসেন", "নুসরাত জাহান", "তানভীর আহমেদ", "সাদিয়া ইসলাম", "রাকিব হাসান", "মিম আক্তার",
    "ফাহিম রহমান", "জান্নাতুল ফেরদৌস", "ইমরান কবির", "তাসনিম সুলতানা", "শাফিন চৌধুরী", "রিমা দাস",
]


class Command(BaseCommand):
    help = "Fill an EMPTY development database with invented people and records, to look around in."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Password for every demo login (default: random, printed at the end)")

    @transaction.atomic
    def handle(self, password=None, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is only for development (DEBUG=True).")
        if CustomUser.objects.exists():
            raise CommandError("The database already has accounts. Use a new, empty database.")
        random.seed(7)
        self.password = password or get_random_string(10)
        self.today = timezone.localdate()
        call_command("setup_client", "cscz", stdout=self.stdout)

        manager = CustomUser.objects.create_superuser("manager@example.com", self.password, phone_number="01700000000")
        ClassLevel.objects.filter(is_active=True).update(monthly_fee=1500, admission_fee=500)
        levels = [ClassLevel.objects.get(name="দশম", group=g) for g in ("science", "commerce")]
        shift = Shift.objects.create(name="বিকাল")
        Shift.objects.create(name="সকাল")
        batch = Batch.objects.create(name="প্রজাপতি", shift=shift, capacity=20)
        Batch.objects.create(name="তটিনী", shift=shift, capacity=15, is_extra_care=True)

        teachers = [self.teacher(i, *row) for i, row in enumerate(TEACHERS, start=1)]
        self.routine(levels, batch, teachers)
        students = [self.student(i, name, levels[i % 3 == 0], batch) for i, name in enumerate(STUDENTS, start=1)]
        self.guardian(students[:2])
        self.records(students, manager, teachers)
        self.waiting_room(levels[0], shift)

        self.stdout.write(self.style.SUCCESS("\nDemo logins, all with the password: " + self.password))
        for who in ("manager", "teacher1", "student1", "guardian"):
            self.stdout.write(f"  {who}@example.com")

    def user(self, key, role, number):
        return CustomUser.objects.create_user(
            f"{key}@example.com", self.password, role=role, phone_number=f"017000{number:05d}"
        )

    def teacher(self, i, name, background, subjects):
        teacher = Teacher.objects.create(
            user=self.user(f"teacher{i}", Role.TEACHER, 100 + i), name=name, background=background,
            present_address="ভাটিয়ারী", monthly_salary=8000, profile_completed=True, is_approved=True,
        )
        teacher.demo_subjects = subjects
        return teacher

    def routine(self, levels, batch, teachers):
        hour = 15
        for teacher in teachers:
            for name in teacher.demo_subjects:
                subject = Subject.objects.get(name=name)
                level = next((lv for lv in levels if subject in lv.subjects.all()), None)
                RoutineSlot.objects.create(
                    batch=batch, class_level=level, subject=subject, teacher=teacher, days=[],
                    start_time=time(hour, 0), end_time=time(hour, 50), room="১",
                )
                hour += 1

    def student(self, i, name, level, batch):
        student = Student.objects.create(
            user=self.user(f"student{i}", Role.STUDENT, 200 + i), name=name, class_level=level, batch=batch,
            guardian_phone=f"018000{i:05d}", profile_completed=True, is_approved=True,
            joined_on=self.today - timedelta(days=75), needs_extra_care=i % 5 == 0,
            discount_percent=50 if i == 4 else 0,
        )
        student.subjects.set(level.subjects.all())
        return student

    def guardian(self, children):
        guardian = Guardian.objects.create(
            user=self.user("guardian", Role.GUARDIAN, 300), name="নমুনা অভিভাবক", profile_completed=True,
            is_approved=True,
        )
        guardian.children.set(children)

    def records(self, students, manager, teachers):
        S = Attendance.Status
        for back in range(1, 25):
            day = self.today - timedelta(days=back)
            Attendance.objects.bulk_create(
                Attendance(student=s, date=day, marked_by=manager,
                           status=random.choices([S.PRESENT, S.LATE, S.ABSENT], [85, 7, 8])[0])
                for s in students
            )
        exam = Exam.objects.create(
            name="সাপ্তাহিক MCQ পরীক্ষা ৪", out_of=30, date=self.today - timedelta(days=6), is_published=True
        )
        Exam.objects.create(name="এসএসসি স্পেশাল মডেল টেস্ট", kind=Exam.Kind.MODEL, date=self.today)
        for s in students:
            for subject in s.subjects.all():
                Mark.objects.create(exam=exam, student=s, subject=subject, score=random.randint(13, 30))

        for back in (2, 1, 0):
            month = first_of_month(first_of_month(self.today) - timedelta(days=28 * back))
            generate_monthly_invoices(month, month.replace(day=10))
        for i, s in enumerate(students):
            create_admission_invoice(s)
            for invoice in list(s.invoices.order_by("period"))[: 4 if i % 3 else 2]:
                record_payment(invoice, manager, amount=invoice.amount - invoice.discount, method="cash",
                               paid_on=min(invoice.due_date, self.today), reference="")
        SalaryPayment.objects.create(
            teacher=teachers[0], period=first_of_month(self.today), amount=Decimal(8000), paid_on=self.today
        )
        Expense.objects.create(title="শিট প্রিন্ট", category=Expense.Category.PRINT, amount=1200)

        physics = Subject.objects.get(name="পদার্থবিজ্ঞান")
        common = {"class_level": students[0].class_level, "batch": students[0].batch}
        Homework.objects.create(
            title="নিউটনের দ্বিতীয় সূত্রের অঙ্ক", details="অনুশীলনীর ৩, ৫ ও ৮ নম্বর অঙ্ক খাতায় করে ছবি তুলে দাও।",
            teacher=teachers[1], subject=physics, due_date=self.today + timedelta(days=2), **common,
        )
        quiz = Quiz.objects.create(
            title="বল ও গতি কুইক টেস্ট", teacher=teachers[1], subject=physics, duration_minutes=5, is_published=True,
            starts_at=timezone.now(), **common,
        )
        add_question(quiz, "ত্বরণের একক কোনটি?", 1, ["m/s", "m/s²", "N", "kg"], 1)
        add_question(quiz, "ভর ও ত্বরণের গুণফল কী?", 1, ["কাজ", "ক্ষমতা", "বল", "ভরবেগ"], 2)

        Notice.objects.create(
            title="শুক্রবার সকাল ৯টায় মডেল টেস্ট", body="প্রবেশের সময় আইডি কার্ড সাথে আনতে হবে।", created_by=manager
        )
        Message.objects.create(sender=manager, recipient=students[0].user, subject="শিট নিয়ে যাও",
                               body="রসায়ন ৩য় অধ্যায়ের শিট অফিসে আছে।")
        Feedback.objects.create(student=students[1], rating=5, comment="", may_publish=False)

    def waiting_room(self, level, shift):
        waiting = Student.objects.create(
            user=self.user("newstudent", Role.STUDENT, 400), name="নতুন আবেদনকারী", class_level=level, shift=shift,
            guardian_phone="01800000999", profile_completed=True,
        )
        waiting.subjects.set(level.subjects.all()[:4])
        Enquiry.objects.create(name="সামিয়া আক্তার", phone="01900000001", class_level=level)
        Enquiry.objects.create(
            name="নাঈম উদ্দিন", phone="01900000002", class_level=level, status=Enquiry.Status.TRIAL,
            trial_start=self.today - timedelta(days=3),
        )
