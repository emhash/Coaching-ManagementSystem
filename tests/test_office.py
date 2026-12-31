from datetime import date, timedelta
from io import StringIO

from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from attendance.forms import RegisterForm
from attendance.models import AbsenceNote, Attendance
from fees.models import Fee, Payment
from home.navigation import OFFICE, STUDENT, TEACHER
from home.services import merit_list
from home.views.office import PAGES
from home.views.student import PAGES as STUDENT_PAGES
from home.views.teacher import PAGES as TEACHER_PAGES
from users.models import (
    ApplyForLeave,
    CreateExam,
    CustomUser,
    MakeBatch,
    MarksOfStudent,
    MessageForStudent,
    MessageForTeacher,
    Student,
)
from website.models import Announcement, ContactMessage

from .base import PASSWORD, SchoolCase


def office(page):
    return reverse("office", args=[page])


class OfficeCase(SchoolCase):
    def setUp(self):
        self.client.force_login(self.admin)


class AccessTests(OfficeCase):
    def staff(self, *permissions):
        user = CustomUser.objects.create_user("clerk@example.com", PASSWORD, is_staff=True)
        user.user_permissions.set(Permission.objects.filter(codename__in=permissions))
        return user

    def test_every_page_opens_empty_and_menus_point_to_real_pages(self):
        for page in PAGES:
            self.assertEqual(self.client.get(office(page)).status_code, 200, page)
        for menu, pages in ((OFFICE, PAGES), (STUDENT, STUDENT_PAGES), (TEACHER, TEACHER_PAGES)):
            for _, items in menu:
                for item in items:
                    self.assertIn(item[1], pages)
        for title, items in OFFICE:
            for item in items:
                self.assertEqual(item[4], PAGES[item[1]][1] or "", item[0])

    def test_other_roles_are_stopped(self):
        for who in (self.student, self.teacher, self.guardian):
            for page in PAGES:
                self.assertEqual(self.status(who, office(page)), 403)
            self.assertEqual(self.status(who, reverse("office_student", args=[self.student.pk])), 403)

    def test_staff_with_few_permissions(self):
        clerk = self.staff("view_student")
        self.assertEqual(self.status(clerk, office("students")), 200)
        self.assertEqual(self.status(clerk, office("fees")), 403)
        self.assertNotContains(self.client.get(office("home")), office("accounts"))
        # may look at a student, may not change or see the money
        page = self.client.get(reverse("office_student", args=[self.student.pk]))
        self.assertIsNone(page.context["fees"])
        self.assertEqual(self.client.post(reverse("office_student", args=[self.student.pk])).status_code, 403)
        password = reverse("office_password", args=["student", self.student.pk])
        self.assertEqual(self.client.post(password).status_code, 403)

    def test_staff_password_cannot_be_reset_here(self):
        CustomUser.objects.filter(pk=self.teacher.user_id).update(is_staff=True)
        self.assertEqual(self.client.post(reverse("office_password", args=["teacher", self.teacher.pk])).status_code, 403)


class PeopleTests(OfficeCase):
    def test_approve_and_refuse(self):
        waiting = self.make_student(self.math, s_approval=False)
        refused = self.make_student(self.math, s_approval=False)
        post = {"kind": "student", "batch": self.batch.pk}
        self.client.post(office("approvals"), {**post, "id": waiting.pk, "action": "approve"})
        self.client.post(office("approvals"), {**post, "id": refused.pk, "action": "refuse"})
        waiting.refresh_from_db()
        refused.user.refresh_from_db()
        self.assertTrue(waiting.s_approval)
        self.assertEqual(waiting.fees.get().kind, "admission")
        self.assertFalse(refused.user.is_active)
        self.assertFalse(Student.objects.waiting().exists())

    def test_full_batch_is_refused(self):
        self.make_student(self.math, batch=self.other_batch)
        waiting = self.make_student(self.math, s_approval=False)
        self.client.post(office("approvals"), {
            "kind": "student", "id": waiting.pk, "batch": self.other_batch.pk, "action": "approve",
        })
        waiting.refresh_from_db()
        self.assertFalse(waiting.s_approval)

    def test_admission_at_the_desk(self):
        enquiry = ContactMessage.objects.create(name="Mitu", phone="01755555555")
        response = self.client.post(office("admit") + f"?enquiry={enquiry.pk}", {
            "s_name": "Mitu", "login_phone": "+880 1755-555555", "guardian_phone": "01755555555",
            "class_subjects": self.level.pk, "batch": self.batch.pk, "your_subjects": [self.math.pk], "discount_percent": 0,
        }, follow=True)
        student = Student.objects.get(s_name="Mitu")
        password = response.context["password"]["password"]
        self.assertTrue(student.is_approved)
        self.assertContains(response, password)
        self.assertNotContains(self.client.get(response.redirect_chain[-1][0]), password)  # shown once only
        self.assertTrue(self.client.login(username="01755555555", password=password))
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, "admitted")

    def test_student_who_left_is_kept(self):
        self.client.post(reverse("office_student", args=[self.student.pk]))
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)
        self.assertNotContains(self.client.get(office("students")), self.student.s_name)
        self.assertContains(self.client.get(office("students") + "?state=left"), self.student.s_name)

    def test_search_and_csv(self):
        for text in (self.student.s_name, str(self.student.s_id), self.student.user.phone_number):
            page = self.client.get(office("students"), {"q": text}).context["page"]
            self.assertEqual(list(page), [self.student])
        Student.objects.filter(pk=self.student.pk).update(s_name="=1+1")
        self.assertIn("'=1+1", self.client.get(office("students") + "?csv=1").content.decode())


class StudyTests(OfficeCase):
    def test_merit_list(self):
        exam = CreateExam.objects.create(exam_name="Model", out_of=50)
        for student, mark in ((self.student, 40), (self.classmate, 10)):
            MarksOfStudent.objects.create(std=student, subject="গনিত", exam_type=exam, mark=mark)
        subjects, rows = merit_list(exam, self.level)
        self.assertEqual([(r["student"], r["position"], r["passed"]) for r in rows],
                         [(self.student, 1, True), (self.classmate, 2, False)])
        self.assertEqual(self.client.get(office("merit") + "?csv=1")["Content-Type"], "text/csv; charset=utf-8")
        self.client.post(office("exams"), {"action": "delete", "id": exam.pk})
        self.assertTrue(CreateExam.objects.exists())  # has marks, stays
        self.client.post(office("exams"), {"action": "publish", "id": exam.pk})
        exam.refresh_from_db()
        self.assertTrue(exam.is_published)

    def test_routine_clash_is_shown(self):
        data = {"class_name": self.level.pk, "batch": self.other_batch.pk, "subject": self.math.pk,
                "teacher": self.teacher.pk, "start_class": "09:30", "end_class": "10:30"}
        self.assertEqual(self.client.post(office("routine"), data).status_code, 200)
        self.assertEqual(MakeBatch.objects.count(), 2)
        self.client.post(office("routine"), {**data, "start_class": "10:00", "days": [5, 6]})
        self.assertEqual(MakeBatch.objects.count(), 3)

    def test_leave_note_reaches_the_register(self):
        today = timezone.localdate()
        self.client.force_login(self.guardian.user)
        url = reverse("guardian_child", args=[self.student.pk, "leave"])
        self.client.post(url, {"from_date": today, "to_date": today - timedelta(days=1), "reason": "x"})
        self.assertFalse(AbsenceNote.objects.exists())
        self.client.post(url, {"from_date": today, "to_date": today, "reason": "জ্বর"})
        self.assertEqual(AbsenceNote.objects.get().sent_by, self.guardian.user)
        form = RegisterForm(students=[self.student, self.classmate], day=today)
        self.assertEqual([(field.initial, note) for _, field, note in form.rows()], [("absent", "জ্বর"), ("present", None)])

    def test_office_can_mark_any_batch(self):
        url = office("attendance") + f"?batch={self.batch.pk}"
        self.client.post(url, {f"s{self.student.pk}": "absent", f"s{self.classmate.pk}": "present"})
        self.assertEqual(Attendance.objects.filter(status="absent").get().student, self.student)
        self.assertContains(self.client.get(office("attendance")), "wa.me/8801811111111")


class MoneyTests(OfficeCase):
    def test_bill_collect_and_receipt(self):
        self.client.post(office("fees"), {"action": "monthly", "m-month": "2099-03", "m-last_date": "2099-03-10"})
        fee = Fee.objects.get(student=self.student)
        url = reverse("collect", args=[fee.pk])
        self.client.post(url, {"amount": 1200, "method": "cash", "paid_on": "2099-03-05"})
        self.assertFalse(Payment.objects.exists())  # more than the due
        response = self.client.post(url, {"amount": 600, "method": "cash", "paid_on": "2099-03-05"})
        self.assertRedirects(response, reverse("receipt", args=[Payment.objects.get().pk]))
        self.assertEqual(fee.balance(), 400)
        page = self.client.get(office("accounts") + "?month=2099-03")
        self.assertEqual(page.context["money"]["income"], 600)

    def test_exam_fee_for_a_class(self):
        self.client.post(office("fees"), {
            "action": "class", "c-level": self.level.pk, "c-kind": "exam", "c-month": "2099-03-01", "c-amount": 200,
            "c-last_date": "2099-03-10",
        })
        self.assertEqual(Fee.objects.filter(kind="exam", month=date(2099, 3, 1)).count(), 2)


class TalkTests(OfficeCase):
    def test_notice_reaches_the_right_people(self):
        for audience in ("public", "student", "teacher"):
            Announcement.objects.create(title=f"for-{audience}", audience=audience)
        Announcement.objects.create(title="for-old", audience="public", last_date=date(2020, 1, 1), date=date(2020, 1, 1))
        self.client.force_login(self.student.user)
        seen = self.client.get(reverse("student_dashb", args=["notice"])).content.decode()
        self.client.logout()
        website = self.client.get("/").content.decode()
        self.assertEqual([a in seen for a in ("for-public", "for-student", "for-teacher", "for-old")], [True, True, False, False])
        self.assertEqual([a in website for a in ("for-public", "for-student", "for-old")], [True, False, False])

    def test_message_to_batch_is_escaped(self):
        self.client.post(office("messages"), {"batch": self.batch.pk, "headline": "hi", "description": "<script>x</script>"})
        self.assertEqual(MessageForStudent.objects.count(), 2)
        self.assertNotIn("<script", MessageForStudent.objects.first().description)
        self.client.post(office("messages"), {"batch": self.batch.pk, "student": self.student.pk, "headline": "two"})
        self.assertEqual(MessageForStudent.objects.count(), 2)

    def test_leave_decision_tells_the_teacher(self):
        leave = ApplyForLeave.objects.create(
            teacher=self.teacher, reason_for_apply="x", description="x", from_date="2099-01-01", to_date="2099-01-02"
        )
        self.client.post(office("leaves"), {"id": leave.pk, "action": "approved"})
        leave.refresh_from_db()
        self.assertEqual(leave.status, "approved")
        self.assertTrue(MessageForTeacher.objects.filter(message_for=self.teacher).exists())


class DemoTests(TestCase):
    def test_only_for_an_empty_test_database(self):
        with self.assertRaises(CommandError):
            call_command("demo_data")  # tests run with DEBUG off
        with override_settings(DEBUG=True):
            call_command("demo_data", stdout=StringIO())
            self.assertRaises(CommandError, call_command, "demo_data")
        self.assertTrue(self.client.login(username="01700000000", password="demo12345"))
        for page in PAGES:
            self.assertEqual(self.client.get(office(page)).status_code, 200, page)
