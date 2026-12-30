import json
import unicodedata
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.academics.models import ClassLevel, Subject
from apps.quizzes.models import Quiz
from apps.quizzes.services import add_question
from apps.website.models import Post, Service, SiteSettings

CLIENTS = Path(__file__).resolve().parents[2] / "clients"


class Command(BaseCommand):
    help = "Load one client's website text, classes and subjects from website/clients/<name>.json. Safe to repeat."

    def add_arguments(self, parser):
        parser.add_argument("client", choices=sorted(p.stem for p in CLIENTS.glob("*.json")))

    @transaction.atomic
    def handle(self, client, **options):
        # Bangla য় has two encodings; use one so names match what is in the database
        text = unicodedata.normalize("NFC", (CLIENTS / f"{client}.json").read_text(encoding="utf-8"))
        data = json.loads(text)

        SiteSettings.objects.update_or_create(pk=1, defaults=data["settings"])
        for order, (title, description) in enumerate(data["services"], start=1):
            Service.objects.update_or_create(title=title, defaults={"description": description, "order": order})

        offered = []
        for row in data["classes"]:
            level, created = ClassLevel.objects.get_or_create(
                name=row["name"], group=row["group"], defaults={"order": row["order"]}
            )
            offered.append(level.pk)
            if created or not level.subjects.exists():
                level.subjects.set([Subject.objects.get_or_create(name=name)[0] for name in row["subjects"]])
        closed = ClassLevel.objects.exclude(pk__in=offered).filter(is_active=True)
        if closed:
            names = ", ".join(map(str, closed))
            ClassLevel.objects.exclude(pk__in=offered).update(is_active=False)
            self.stdout.write(f"Admission switched off for classes this client does not offer: {names}")

        self.load_quiz(data["sample_quiz"])
        for row in data["posts"]:
            Post.objects.get_or_create(slug=row["slug"], defaults={
                "title": row["title"], "summary": row["summary"], "body": row["body"], "published_on": row["date"],
            })
        self.stdout.write(self.style.SUCCESS(f"{data['settings']['name']} is ready."))

    def load_quiz(self, data):
        if Quiz.objects.filter(is_sample=True).exists():
            return
        name, group = data["class"]
        level = ClassLevel.objects.filter(name=name, group=group).first()
        if level is None:
            raise CommandError(f"sample_quiz uses an unknown class: {name} {group}")
        quiz = Quiz.objects.create(
            title=data["title"], class_level=level, is_sample=True, is_published=True,
            subject=Subject.objects.get_or_create(name=data["subject"])[0],
        )
        for q in data["questions"]:
            add_question(quiz, q["text"], 1, q["options"], q["correct"])
