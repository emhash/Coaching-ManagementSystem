"""Who can open what."""
from datetime import time

from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse

from apps.academics.models import Homework, StudyNote
from apps.communication.models import Message, Notice
from apps.users.models import Student

from . import factories as f


class AccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = s = f.School()
        cls.mine = f.student(s.level, s.batch, [s.math])
        cls.classmate = f.student(s.level, s.batch, [s.higher_math])
        cls.other_teacher = f.teacher()
        s.add_slot(cls.other_teacher, s.higher_math, time(11), time(12))
        cls.guardian = f.guardian(cls.mine)
        cls.manager = f.manager()

    def status(self, user, name, *args):
        self.client.force_login(user)
        return self.client.get(reverse(name, args=args)).status_code

    def test_similar_subject_names_do_not_mix(self):
        self.assertEqual(list(Student.objects.taught_by(self.school.teacher)), [self.mine])

    def test_student_pages(self):
        page = "exams:student_results"
        self.assertEqual(self.status(self.mine.user, page, self.mine.pk), 200)
        self.assertEqual(self.status(self.classmate.user, page, self.mine.pk), 404)
        self.assertEqual(self.status(self.guardian.user, page, self.mine.pk), 200)
        self.assertEqual(self.status(self.guardian.user, page, self.classmate.pk), 404)
        self.assertEqual(self.status(self.school.teacher.user, page, self.mine.pk), 200)
        self.assertEqual(self.status(self.other_teacher.user, page, self.mine.pk), 404)
        self.assertEqual(self.status(self.manager, page, self.mine.pk), 200)

    def test_teachers_do_not_see_fees(self):
        self.assertEqual(self.status(self.school.teacher.user, "finance:student_fees", self.mine.pk), 403)
        self.assertEqual(self.status(self.guardian.user, "finance:student_fees", self.mine.pk), 200)

    def test_unapproved_and_anonymous(self):
        waiting = f.teacher(is_approved=False)
        self.client.force_login(waiting.user)
        self.assertRedirects(self.client.get(reverse("dashboard:home")), reverse("users:onboarding"))
        self.client.logout()
        response = self.client.get(reverse("dashboard:student_overview", args=[self.mine.pk]))
        self.assertEqual(response.status_code, 302)

    def test_only_managers_reach_office_screens(self):
        for user in (self.mine.user, self.school.teacher.user, self.guardian.user):
            for name in ("dashboard:student_list", "finance:summary", "dashboard:admit", "dashboard:approvals"):
                self.assertEqual(self.status(user, name), 403, (user.role, name))

    def test_teacher_cannot_touch_another_teachers_homework(self):
        homework = Homework.objects.create(
            title="x", details="x", teacher=self.school.teacher, class_level=self.school.level,
            subject=self.school.math, due_date="2030-01-01",
        )
        self.client.force_login(self.other_teacher.user)
        self.assertEqual(self.client.post(reverse("academics:homework_delete", args=[homework.pk])).status_code, 404)
        self.assertEqual(self.status(self.classmate.user, "academics:homework_detail", self.classmate.pk, homework.pk), 404)

    def test_teacher_can_only_post_to_own_group(self):
        self.client.force_login(self.school.teacher.user)
        data = {"title": "x", "details": "x", "class_level": self.school.level.pk, "due_date": "2030-01-01"}
        url = reverse("academics:homework_create")
        self.client.post(url, {**data, "subject": self.school.higher_math.pk})
        self.assertFalse(Homework.objects.exists())
        self.client.post(url, {**data, "subject": self.school.math.pk})
        self.assertEqual(Homework.objects.get().teacher, self.school.teacher)

    def make_note(self):
        note = StudyNote(
            title="n", teacher=self.school.teacher, class_level=self.school.level, subject=self.school.math
        )
        note.file.save("test-note.pdf", ContentFile(b"pdf"))
        self.addCleanup(note.file.delete, save=False)
        return note

    def test_edit_note_keeps_its_file(self):
        note = self.make_note()
        url = reverse("academics:studynote_update", args=[note.pk])
        self.client.force_login(self.school.teacher.user)
        self.assertContains(self.client.get(url), "test-note")
        self.client.post(url, {
            "title": "renamed", "class_level": self.school.level.pk, "subject": self.school.math.pk,
        })
        old_name = note.file.name
        note.refresh_from_db()
        self.assertEqual((note.title, note.file.name), ("renamed", old_name))

    def test_note_download(self):
        note = self.make_note()
        name = "academics:note_download"
        self.assertEqual(self.status(self.mine.user, name, note.pk), 200)
        self.assertEqual(self.status(self.guardian.user, name, note.pk), 200)
        self.assertEqual(self.status(self.classmate.user, name, note.pk), 404)
        self.assertEqual(self.status(self.other_teacher.user, name, note.pk), 404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse(name, args=[note.pk])).status_code, 302)

    def test_messages_and_notices_are_private(self):
        message = Message.objects.create(recipient=self.mine.user, subject="hi")
        self.assertEqual(self.status(self.classmate.user, "communication:message", message.pk), 404)
        self.assertEqual(self.status(self.mine.user, "communication:message", message.pk), 200)
        Notice.objects.create(title="personal", audience="student", student=self.mine)
        self.assertEqual(Notice.objects.visible_to(self.mine.user).count(), 1)
        self.assertEqual(Notice.objects.visible_to(self.guardian.user).count(), 1)
        self.assertEqual(Notice.objects.visible_to(self.classmate.user).count(), 0)
