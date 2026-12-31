import json
import unicodedata
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from users.models import ClassWithSubject
from website.models import Blog, Category, Faq, SampleQuestion, SiteInfo

CLIENTS = Path(__file__).resolve().parents[2] / "clients"


def plain(text):
    # Bangla য় has two encodings; compare them as one
    return unicodedata.normalize("NFC", text or "").strip()


class Command(BaseCommand):
    help = "Put one client's name, phone, address and texts on the website, from website/clients/<name>.json"

    def add_arguments(self, parser):
        parser.add_argument("client", choices=sorted(p.stem for p in CLIENTS.glob("*.json")))

    @transaction.atomic
    def handle(self, client, **options):
        data = json.loads((CLIENTS / f"{client}.json").read_text(encoding="utf-8"))
        SiteInfo.objects.update_or_create(pk=1, defaults=data["site"])
        for order, (icon, title, text) in enumerate(data["categories"], start=1):
            Category.objects.update_or_create(title=title, defaults={"icon": icon, "text": text, "order": order})
        for order, (question, answer) in enumerate(data.get("faqs", []), start=1):
            Faq.objects.update_or_create(question=question, defaults={"answer": answer, "order": order})
        for order, (question, options, correct) in enumerate(data.get("questions", []), start=1):
            answers = {f"option_{n}": text for n, text in enumerate(options, start=1)}
            SampleQuestion.objects.update_or_create(
                question=question, defaults={**answers, "correct": correct, "order": order}
            )
        for blog in data["blogs"]:
            Blog.objects.get_or_create(title=blog["title"], defaults=blog)

        closed = {plain(name) for name in data["closed_classes"]}
        for level in ClassWithSubject.objects.filter(is_open=True):
            if plain(level.s_class) in closed:
                level.is_open = False
                level.save(update_fields=["is_open"])
                self.stdout.write(f"Admission closed for class {level} (change it in the admin panel)")
        self.stdout.write(self.style.SUCCESS(f"{data['site']['name']} is ready."))
