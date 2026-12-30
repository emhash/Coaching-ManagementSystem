"""Open every page that needs no special input, as every role, on demo data."""
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import get_resolver, reverse

from apps.users.models import CustomUser
from apps.website.models import Enquiry

SKIP = {"admin", "logout"}


def simple_urls():
    for namespace, (_, resolver) in get_resolver().namespace_dict.items():
        if namespace in SKIP:
            continue
        for name in {k for k in resolver.reverse_dict if isinstance(k, str)}:
            params = resolver.reverse_dict.getlist(name)[0][0][0][1]
            if name not in SKIP and params in ([], ["pk"]):
                yield f"{namespace}:{name}", bool(params)


@override_settings(DEBUG=True)
class EveryPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with open("/dev/null", "w") as quiet:
            call_command("seed_demo", password="Demo-pass-1", stdout=quiet)

    def test_no_page_crashes(self):
        opened = 0
        for email in ("manager", "teacher1", "teacher2", "student1", "guardian", None):
            self.client.logout()
            if email:
                user = CustomUser.objects.get(email=f"{email}@example.com")
                self.client.force_login(user)
            for name, needs_pk in simple_urls():
                for pk in ([user.student.pk] if email == "student1" and "student" in name else [1]) if needs_pk else [None]:
                    url = reverse(name, args=[pk] if needs_pk else [])
                    with self.subTest(user=email, url=url):
                        response = self.client.get(url)
                        self.assertIn(response.status_code, (200, 302, 403, 404, 405))
                        opened += response.status_code == 200
        self.assertGreater(opened, 100)

    def test_csv_export(self):
        self.client.force_login(CustomUser.objects.get(email="manager@example.com"))
        response = self.client.get(reverse("dashboard:invoice_list") + "?export=csv")
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")

    def test_bad_filter_is_ignored(self):
        self.client.force_login(CustomUser.objects.get(email="manager@example.com"))
        response = self.client.get(reverse("dashboard:student_list") + "?class_level=abc&page=1")
        self.assertEqual(response.status_code, 200)

    def test_public_enquiry(self):
        before = Enquiry.objects.count()
        data = {"name": "Mitu", "phone": "+8801712345678"}
        url = reverse("website:home")
        self.client.post(url, {**data, "website": "http://spam"})
        self.client.post(url, {**data, "phone": "123"})
        self.assertEqual(Enquiry.objects.count(), before)
        self.client.post(url, data)
        self.assertEqual(Enquiry.objects.first().phone, "01712345678")
