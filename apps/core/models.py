from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("তৈরি হয়েছে", auto_now_add=True)
    updated_at = models.DateTimeField("হালনাগাদ", auto_now=True)

    class Meta:
        abstract = True


class SingletonModel(models.Model):
    """One-row table, e.g. site settings. Use ``Model.load()``."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        return 0, {}

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]
