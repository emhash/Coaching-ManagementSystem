import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "One time, after upgrading: move old notes, schedules and leave papers out of the public media folder."
    legacy = ("notes", "xm_schedule", "tacher_reasons", "coaching.pdf")

    def handle(self, **options):
        source, target = Path(settings.MEDIA_ROOT), Path(settings.PRIVATE_MEDIA_ROOT)
        target.mkdir(parents=True, exist_ok=True)
        moved = 0
        for name in self.legacy:
            root = source / name
            files = [root] if root.is_file() else [f for f in root.rglob("*") if f.is_file()] if root.is_dir() else []
            for file in files:
                destination = target / file.relative_to(source)
                if destination.exists():
                    self.stderr.write(f"Skipped, already there: {destination}")
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(file, destination)
                moved += 1
        self.stdout.write(self.style.SUCCESS(f"{moved} files moved to {target}"))
