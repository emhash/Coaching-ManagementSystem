"""register_all(models): a usable admin for many models without a class for each."""
from django.contrib import admin
from django.db import models


def register_all(*model_list, **options):
    for model in model_list:
        fields = [f for f in model._meta.fields if not isinstance(f, (models.TextField, models.FileField, models.JSONField))]
        attributes = {
            "list_display": [f.name for f in fields if f.name not in ("created_at", "updated_at")][:7],
            "list_filter": [f.name for f in fields if f.choices or isinstance(f, models.BooleanField)],
            "list_select_related": True,
            "raw_id_fields": [f.name for f in fields if f.is_relation and f.related_model._meta.app_label == "users"],
            "list_per_page": 50,
            **options,
        }
        admin.site.register(model, type(f"{model.__name__}Admin", (admin.ModelAdmin,), attributes))
