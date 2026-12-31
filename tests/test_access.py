"""Who can open what."""
from django.core import mail
from django.core.files.base import ContentFile
from django.urls import reverse

from users.models import ApplyForLeave, CustomUser, HomeWork, MessageForStudent, NoteAndSheet, Student

from .base import PASSWORD, SchoolCase, make_user


class LoginTests(SchoolCase):
    def test_email_or_phone(self):
        user = make_user("student", phone_number="01799999999")
        self.assertTrue(self.client.login(username=user.email.upper(), password=PASSWORD))
        self.assertTrue(self.client.login(username="+880 1799-999999", password=PASSWORD))

    def test_two_people_with_one_phone(self):
        make_user("student", phone_number="01799999999")
        second = make_user("student", phone_number="01799999999")
        second.set_password("Another-pass-7")
        second.save()
        self.assertTrue(self.client.login(username="01799999999", password="Another-pass-7"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), second.pk)

    def test_role_cannot_be_invented(self):
        self.client.post(reverse("register_role"), {"role": "admin"})
        self.assertRedirects(self.client.get(reverse("registration")), reverse("register_role"))

    def test_logout_needs_post(self):
        self.client.force_login(self.student.user)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)

    def test_admin_goes_to_office(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse("authentication")), reverse("office", args=["home"]))


class RegistrationTests(SchoolCase):
    def sign_up(self, role):
        self.client.post(reverse("register_role"), {"role": role})
        return self.client.post(reverse("registration"), {
            "email": "new@example.com", "phone_number": "01712345678",
            "password1": "Sundor-din-55", "password2": "Sundor-din-55",
        })

    def test_student_until_approval(self):
        self.sign_up("student")
        url = reverse("authentication")
        self.client.post(url, {"s_name": "Rafi", "class_subjects": self.level.pk, "shift": self.shift.pk,
                               "guardian_phone": "01811111111"})
        self.client.post(url, {"selected_subjects": [self.math.pk]})
        student = Student.objects.get(s_name="Rafi")
        self.assertEqual(list(student.your_subjects.all()), [self.math])
        self.assertRedirects(self.client.get(reverse("student_dashb", args=["home"])), url)  # still waiting
        student.s_approval = True
        student.save()
        self.assertEqual(self.client.get(reverse("student_dashb", args=["home"])).status_code, 200)

    def test_guardian_must_know_id_and_phone(self):
        self.sign_up("guardian")
        guardian = CustomUser.objects.get(email="new@example.com").guardian
        data = {"g_name": "Baba", "child_id": self.student.s_id, "child_phone": "01811111112"}
        self.client.post(reverse("authentication"), data)
        self.assertFalse(guardian.children.exists())
        self.client.post(reverse("authentication"), {**data, "child_phone": "01811111111"})
        self.assertEqual(guardian.children.get(), self.student)


class PageAccessTests(SchoolCase):
    def test_similar_subject_names_do_not_mix(self):
        self.assertEqual(list(Student.objects.of_teacher(self.teacher)), [self.student])

    def test_roles_stay_in_their_own_panel(self):
        student_page, teacher_page = reverse("student_dashb", args=["home"]), reverse("teacher_dashb", args=["home"])
        self.assertEqual(self.status(self.student, teacher_page), 403)
        self.assertEqual(self.status(self.teacher, student_page), 403)
        waiting = self.make_teacher(t_approval=False)
        self.assertEqual(self.status(waiting, teacher_page), 302)

    def test_guardian_sees_only_own_child(self):
        self.assertEqual(self.status(self.guardian, reverse("guardian_child", args=[self.student.pk, "fees"])), 200)
        self.assertEqual(self.status(self.guardian, reverse("guardian_child", args=[self.classmate.pk, "fees"])), 404)

    def test_homework_and_messages(self):
        homework = HomeWork.objects.create(
            title="x", hw_detail="x", last_day_of_submit="2030-01-01", for_class=self.level, batch=self.batch,
            subject=self.math, teacher=self.teacher,
        )
        url = reverse("view_hw", args=[homework.pk])
        self.assertEqual((self.status(self.student, url), self.status(self.classmate, url)), (200, 404))
        self.client.force_login(self.teacher2.user)
        self.assertEqual(self.client.post(reverse("delete_hw", args=[homework.pk])).status_code, 404)
        message = MessageForStudent.objects.create(headline="hi", message_for=self.student)
        url = reverse("seen_message", args=[message.pk])
        self.assertEqual((self.status(self.classmate, url), self.status(self.student, url)), (404, 200))

    def test_files(self):
        note = NoteAndSheet(title="n", for_class=self.level, batch=self.batch, subject=self.math, teacher=self.teacher)
        note.upload_note.save("test-note.pdf", ContentFile(b"pdf"))
        self.addCleanup(lambda: note.upload_note.storage.delete(note.upload_note.name))
        url = reverse("downloadfile", args=["NoteAndSheet", note.pk])
        for who, expected in ((self.student, 200), (self.guardian, 200), (self.teacher, 200), (self.admin, 200),
                              (self.classmate, 404), (self.teacher2, 404)):
            self.assertEqual(self.status(who, url), expected)
        # the direct address is closed too, however it is written
        self.client.force_login(self.student.user)
        for path in ("notes/", "NOTES/", "/notes/", "student/../notes/", "./notes/"):
            name = note.upload_note.name.split("/")[-1]
            self.assertEqual(self.client.get(f"/media/{path}{name}").status_code, 404, path)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_teacher_posts_only_to_own_class(self):
        self.client.force_login(self.teacher.user)
        data = {"title": "x", "hw_detail": "x", "last_day_of_submit": "2030-01-01", "for_class": self.level.pk,
                "batch": self.batch.pk}
        url = reverse("teacher_dashb", args=["hw"])
        self.client.post(url, {**data, "subject": self.higher.pk})
        self.assertFalse(HomeWork.objects.exists())
        self.client.post(url, {**data, "subject": self.math.pk})
        self.assertEqual(HomeWork.objects.get().teacher, self.teacher)


class TeacherPageTests(SchoolCase):
    def test_teacher_sees_only_own_students(self):
        own, other = (reverse("teacher_student", args=[s.pk]) for s in (self.student, self.classmate))
        self.assertEqual((self.status(self.teacher, own), self.status(self.teacher, other)), (200, 404))

    def test_only_own_homework_can_be_edited(self):
        homework = HomeWork.objects.create(
            title="old", hw_detail="x", last_day_of_submit="2030-01-01", for_class=self.level, batch=self.batch,
            subject=self.math, teacher=self.teacher,
        )
        url = reverse("teacher_dashb", args=["hw"]) + f"?edit={homework.pk}"
        self.assertEqual(self.status(self.teacher2, url), 404)
        self.client.force_login(self.teacher.user)
        self.client.post(url, {"title": "new", "hw_detail": "x", "last_day_of_submit": "2030-01-01",
                               "for_class": self.level.pk, "batch": self.batch.pk, "subject": self.math.pk})
        homework.refresh_from_db()
        self.assertEqual((homework.title, HomeWork.objects.count()), ("new", 1))

    def test_leave_paper(self):
        leave = ApplyForLeave(teacher=self.teacher, reason_for_apply="x", description="x")
        leave.attachment.save("test-leave.pdf", ContentFile(b"pdf"))
        self.addCleanup(lambda: leave.attachment.storage.delete(leave.attachment.name))
        url = reverse("downloadfile", args=["ApplyForLeave", leave.pk])
        self.assertEqual([self.status(w, url) for w in (self.teacher, self.admin, self.teacher2)], [200, 200, 404])
        self.assertEqual(self.client.get(reverse("downloadfile", args=["ApplyForLeave", "x"])).status_code, 404)


class ForgottenPasswordTests(SchoolCase):
    def test_reset_by_email(self):
        self.client.post(reverse("password_reset"), {"email": self.student.user.email})
        link = next(line for line in mail.outbox[0].body.splitlines() if "/password/new/" in line)
        page = self.client.get("/" + link.split("/", 3)[3], follow=True)
        self.client.post(page.request["PATH_INFO"], {"new_password1": "Notun-pass-8", "new_password2": "Notun-pass-8"})
        self.assertTrue(self.client.login(username=self.student.user.email, password="Notun-pass-8"))
        self.assertEqual(self.client.post(reverse("password_reset"), {"email": "no@example.com"}).status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
