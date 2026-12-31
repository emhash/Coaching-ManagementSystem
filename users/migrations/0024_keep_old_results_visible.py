from django.db import migrations


def forwards(apps, schema_editor):
    # Students could already see every old result, so old exams stay published
    apps.get_model("users", "CreateExam").objects.update(is_published=True)
    apps.get_model("users", "StudetFeedback").objects.filter(rate_us__lt=1).update(rate_us=None)


class Migration(migrations.Migration):
    dependencies = [("users", "0023_new_fields")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
