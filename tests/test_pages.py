import os

from django.contrib import admin
from django.core.management import call_command
from django.urls import reverse

from home.views.student import PAGES as STUDENT_PAGES
from home.views.student import SHARED_PAGES
from home.views.teacher import PAGES as TEACHER_PAGES
from website.models import ContactMessage, SiteInfo

from .base import SchoolCase


class EveryPageOpens(SchoolCase):
    def test_panels(self):
        for page in STUDENT_PAGES:
            self.assertEqual(self.status(self.student, reverse("student_dashb", args=[page])), 200, page)
        for page in SHARED_PAGES:
            self.assertEqual(self.status(self.guardian, reverse("guardian_child", args=[self.student.pk, page])), 200, page)
        for page in TEACHER_PAGES:
            self.assertEqual(self.status(self.teacher, reverse("teacher_dashb", args=[page])), 200, page)
        self.assertEqual(self.status(self.guardian, reverse("guardian_dashb", args=["home"])), 200)
        self.assertEqual(self.status(self.guardian, reverse("guardian_dashb", args=["notice"])), 200)
        for who in (self.student, self.teacher, self.guardian):
            for name in ("edit_profile", "change_password", "home"):
                self.assertEqual(self.status(who, reverse(name)), 200, name)
            self.assertEqual(self.status(who, reverse("authentication")), 302)  # straight to the panel

    def test_empty_student(self):
        """A new student without a batch must not break any page."""
        lonely = self.make_student()
        lonely.batch = None
        lonely.save()
        for page in STUDENT_PAGES:
            self.assertEqual(self.status(lonely, reverse("student_dashb", args=[page])), 200, page)

    def test_admin_lists(self):
        self.client.force_login(self.admin)
        for model in admin.site._registry:
            name = f"admin:{model._meta.app_label}_{model._meta.model_name}"
            self.assertEqual(self.client.get(reverse(f"{name}_changelist")).status_code, 200, name)


class WebsiteTests(SchoolCase):
    def test_client_content_and_contact_form(self):
        with open(os.devnull, "w") as quiet:
            call_command("setup_client", "cscz", stdout=quiet)
            call_command("setup_client", "cscz", stdout=quiet)
        self.assertContains(self.client.get("/"), SiteInfo.load().phone)
        good = {"name": "Mitu", "phone": "+8801712345678"}
        self.client.post("/", {**good, "website": "spam"})
        self.client.post("/", {**good, "phone": "12"})
        self.assertFalse(ContactMessage.objects.exists())
        self.client.post("/", good)
        self.assertEqual(ContactMessage.objects.get().phone, "01712345678")
