from django.test import TestCase
from django.urls import reverse

from apps.users.forms import StudentOfficeForm
from apps.users.models import CustomUser, Student

from . import factories as f


class LoginTests(TestCase):
    def login(self, name, password=f.PASSWORD):
        return self.client.login(username=name, password=password)

    def test_email_or_phone(self):
        user = f.user("student", phone_number="01712345678")
        self.assertTrue(self.login(user.email.upper()))
        self.assertTrue(self.login("+880 1712-345678"))
        self.assertFalse(self.login("01712345678", "wrong"))

    def test_siblings_sharing_a_phone(self):
        f.user("student", phone_number="01712345678")
        second = f.user("student", phone_number="01712345678")
        second.set_password("Another-pass-7")
        second.save()
        self.assertFalse(self.login("01712345678"[:-1]))
        self.assertTrue(self.login("01712345678", "Another-pass-7"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), second.pk)


class RegistrationTests(TestCase):
    def register(self, role):
        return self.client.post(reverse("users:register", args=[role]), {
            "email": "new@example.com", "phone_number": "01712345678",
            "password1": "Sundor-din-55", "password2": "Sundor-din-55",
        })

    def test_nobody_can_sign_up_as_manager(self):
        self.assertEqual(self.register("manager").status_code, 404)
        self.assertFalse(CustomUser.objects.exists())

    def test_student_journey_until_approval(self):
        school = f.School()
        self.assertRedirects(self.register("student"), reverse("users:onboarding"))
        url = reverse("users:onboarding")
        self.client.post(url, {"name": "Rafi", "class_level": school.level.pk, "shift": school.shift.pk,
                               "guardian_phone": "01811111111"})
        self.client.post(url, {"subjects": [school.math.pk]})
        student = Student.objects.get()
        self.assertTrue(student.profile_completed)
        self.assertIsNotNone(student.student_id)
        self.assertRedirects(self.client.get(reverse("dashboard:home")), url)

        approve = reverse("dashboard:approve", args=["student", student.pk])
        self.assertRedirects(self.client.post(approve), url)  # cannot approve yourself
        self.client.force_login(f.manager())
        self.client.post(approve, {f"s{student.pk}-batch": school.batch.pk})
        student.refresh_from_db()
        self.assertTrue(student.is_approved)
        self.assertEqual(student.invoices.get().amount, 300)

    def test_guardian_needs_matching_id_and_phone(self):
        school = f.School()
        child = f.student(school.level, school.batch, guardian_phone="01899999999")
        self.register("guardian")
        data = {"name": "Baba", "child_id": child.student_id, "child_guardian_phone": "01811111112"}
        url = reverse("users:onboarding")
        self.client.post(url, data)
        self.assertFalse(child.guardians.exists())
        self.client.post(url, {**data, "child_guardian_phone": "01899999999"})
        self.assertEqual(child.guardians.count(), 1)


class SeatTests(TestCase):
    def test_full_batch_refuses_but_editing_a_member_works(self):
        school = f.School()
        inside = [f.student(school.level, school.batch, [school.math]) for _ in range(2)]
        outside = f.student(school.level, school.other_batch, [school.math])

        def errors(student):
            form = StudentOfficeForm({
                "name": student.name, "class_level": school.level.pk, "batch": school.batch.pk,
                "subjects": [school.math.pk], "guardian_phone": "01811111111", "joined_on": "2026-01-01",
                "discount_percent": 0, "status": "active", "is_approved": "on",
            }, instance=student)
            return form.errors

        self.assertIn("batch", errors(outside))
        self.assertEqual(errors(inside[0]), {})
        inside[1].status = "left"
        inside[1].save()
        self.assertEqual(errors(Student.objects.get(pk=outside.pk)), {})


class DeskAdmissionTests(TestCase):
    def test_new_login_works_with_phone(self):
        school = f.School()
        self.client.force_login(f.manager())
        response = self.client.post(reverse("dashboard:admit"), {
            "name": "Desk", "class_level": school.level.pk, "batch": school.batch.pk, "subjects": [school.math.pk],
            "guardian_phone": "01811111111", "joined_on": "2026-12-01", "discount_percent": 0,
        }, follow=True)
        student = Student.objects.get(name="Desk")
        text = str(list(response.context["messages"])[0])
        password = text.split("পাসওয়ার্ড: ")[1][:8]
        self.client.logout()
        self.assertTrue(self.client.login(username="01811111111", password=password))
        self.assertTrue(student.is_approved)
