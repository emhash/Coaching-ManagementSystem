"""Invented people, classes, marks and fees, to look around in every panel. Only for an empty test database."""
import random
from datetime import time, timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from attendance.models import AbsenceNote, Attendance
from fees.models import Expense, Fee, Payment, TeacherPayment
from fees.services import make_monthly_fees
from users.models import (
    Answer,
    Batch,
    ClassWithSubject,
    CreateExam,
    CustomUser,
    Guardian,
    HomeWork,
    HomeWorkSubmission,
    MakeBatch,
    MarksOfStudent,
    MessageForStudent,
    NoticeForStudent,
    Question,
    QuizCategory,
    Shift,
    Student,
    Subjects,
    Teacher,
)
from website.models import Announcement, ContactMessage

PASSWORD = "demo12345"
SUBJECTS = ["গণিত", "পদার্থবিজ্ঞান", "রসায়ন", "ইংরেজি"]
TEACHERS = ["রফিক আহমেদ", "সালমা খাতুন", "তানভীর হাসান", "নাসরিন সুলতানা"]
STUDENTS = ["আরিফ হোসেন", "মাহি ইসলাম", "সাদিয়া রহমান", "রাকিব হাসান", "তাসনিম জাহান", "ফাহিম আহমেদ", "নুসরাত জেরিন",
            "ইমরান কবির", "সুমাইয়া আক্তার", "জুনায়েদ খান"]
QUESTIONS = [("ত্বরণের একক কোনটি?", ["m/s", "m/s²", "N", "kg"], 1), ("ভর ও ত্বরণের গুণফল কী?", ["কাজ", "ক্ষমতা", "বল", "ভরবেগ"], 2)]


class Command(BaseCommand):
    help = "Fill an empty database with invented data and print the demo logins. Needs DEBUG=True."

    @transaction.atomic
    def handle(self, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data has known passwords, so it only works with DEBUG=True.")
        if CustomUser.objects.exclude(is_superuser=True).exists():
            raise CommandError("This database already has people in it. Use an empty one.")
        call_command("setup_client", "cscz", stdout=self.stdout)
        random.seed(7)
        self.today = timezone.localdate()
        self.make_school()
        self.make_people()
        self.make_study()
        self.make_money()
        self.make_talk()
        self.stdout.write(self.style.SUCCESS(
            f"Demo logins, password {PASSWORD}: office 01700000000, teacher 01710000000, student 01720000000, "
            "guardian 01730000000"
        ))

    def user(self, phone, role="", **extra):
        return CustomUser.objects.create_user(f"{phone}@example.com", PASSWORD, phone_number=phone, role=role, **extra)

    def make_school(self):
        self.subjects = [Subjects.objects.create(name=name) for name in SUBJECTS]
        self.level = ClassWithSubject.objects.create(s_class="নবম(বিজ্ঞান)", monthly_fee=1500, admission_fee=500)
        self.level.subjects.set(self.subjects)
        shift = Shift.objects.create(shift_name="বিকাল")
        self.batch = Batch.objects.create(shift=shift, batch_name="শাপলা", max_seat=30)
        Batch.objects.create(shift=shift, batch_name="দোয়েল", max_seat=25)

    def make_people(self):
        self.user("01700000000", is_staff=True, is_superuser=True)
        self.teachers = []
        for n, (name, subject) in enumerate(zip(TEACHERS, self.subjects, strict=True)):
            teacher = Teacher.objects.create(
                user=self.user(f"0171000000{n}", "teacher"), t_name=name, basic_step_of_reg=True, t_approval=True,
                teacher_background="science", monthly_salary=9000,
            )
            MakeBatch.objects.create(
                batch=self.batch, class_name=self.level, subject=subject, teacher=teacher,
                days=[[5, 0, 2], [6, 1, 3], [5, 0, 2], [6, 1, 3]][n], start_class=time(16 + n // 2), end_class=time(17 + n // 2),
            )
            self.teachers.append(teacher)
        self.students = []
        for n, name in enumerate(STUDENTS):
            student = Student.objects.create(
                user=self.user(f"0172000000{n}", "student"), s_name=name, class_subjects=self.level, batch=self.batch,
                shift=self.batch.shift, guardian_phone=f"0173000000{n}", basic_step_of_reg=True, choose_subjects=True,
                s_approval=n < 9, needs_extra_class=n == 4, discount_percent=25 if n == 5 else 0,
            )
            student.your_subjects.set(self.subjects)
            if n < 9:
                self.students.append(student)
        Student.objects.update(created_at=timezone.now() - timedelta(days=70))
        guardian = Guardian.objects.create(
            user=self.user("01730000000", "guardian"), g_name="আনোয়ার হোসেন", basic_step_of_reg=True, g_approval=True
        )
        guardian.children.add(self.students[0], self.students[1])

    def make_study(self):
        for student in self.students:
            Attendance.objects.bulk_create([
                Attendance(student=student, date=self.today - timedelta(days=n),
                           status=random.choices(["present", "late", "absent"], [8, 1, 1])[0])
                for n in range(25) if (self.today - timedelta(days=n)).weekday() != 4
            ])
        for name, published in (("অক্টোবর মডেল টেস্ট", True), ("নভেম্বর মডেল টেস্ট", True), ("ডিসেম্বর মডেল টেস্ট", False)):
            exam = CreateExam.objects.create(exam_name=name, out_of=50, is_published=published)
            for student in self.students if published else []:
                for subject in self.subjects:
                    MarksOfStudent.objects.create(
                        std=student, subject=subject.name, exam_type=exam, batch=self.batch, mark=random.randint(18, 49)
                    )
        physics = {"teacher": self.teachers[1], "subject": self.subjects[1]}
        homework = HomeWork.objects.create(
            title="নিউটনের সূত্র", hw_detail="<p>৩, ৫ ও ৮ নম্বর অঙ্ক</p>", for_class=self.level, batch=self.batch,
            last_day_of_submit=self.today + timedelta(days=2), **physics,
        )
        HomeWorkSubmission.objects.create(homework=homework, student=self.students[1], answer="৩ নম্বরের উত্তর ১৫ N")
        quiz = QuizCategory.objects.create(
            name="বল ও গতি", class_name=self.level, duration=10, start_from=timezone.now(), **physics
        )
        for text, options, right in QUESTIONS:
            question = Question.objects.create(category=quiz, ques_name=text)
            for n, option in enumerate(options):
                Answer.objects.create(qustion=question, answer=option, is_correct=n == right)

    def make_money(self):
        last_month = (self.today.replace(day=1) - timedelta(days=1)).replace(day=1)
        for month in (last_month, self.today):
            make_monthly_fees(month, month.replace(day=10))
        for n, fee in enumerate(Fee.objects.with_totals()):
            if n % 3:
                Payment.objects.create(fee=fee, amount=fee.payable, paid_on=self.today)
        TeacherPayment.objects.create(teacher=self.teachers[0], month=last_month, amount=9000)
        Expense.objects.create(title="মার্কার ও কাগজ", amount=850)

    def make_talk(self):
        Announcement.objects.create(title="শুক্রবার মডেল টেস্ট", body="সকাল ৯টায় শুরু।", audience="public", is_pinned=True)
        Announcement.objects.create(title="মাসিক সভা", body="শনিবার বিকাল ৫টায় অফিসে।", audience="teacher")
        NoticeForStudent.objects.create(
            notice="কাল ক্যালকুলেটর আনবে", batch=self.batch, teacher=self.teachers[0],
            notice_last_for=self.today + timedelta(days=3),
        )
        MessageForStudent.objects.create(headline="নতুন শিট অফিস থেকে নিয়ে যাও", message_for=self.students[0])
        AbsenceNote.objects.create(
            student=self.students[2], from_date=self.today, to_date=self.today + timedelta(days=1), reason="জ্বর"
        )
        ContactMessage.objects.create(name="মিতু আক্তার", phone="01740000000", message="বিকালের ব্যাচে আসন আছে?")
