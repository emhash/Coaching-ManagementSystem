"""Point profiles at the new academics tables and add the new fields."""
import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("users", "0023_copy_study_setup")]

    operations = [
        migrations.AlterField(
            model_name="student",
            name="batch",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="students",
                to="academics.batch",
                verbose_name="ব্যাচ",
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="class_level",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="students",
                to="academics.classlevel",
                verbose_name="শ্রেণি",
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="shift",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="students",
                to="academics.shift",
                verbose_name="পছন্দের শিফট",
            ),
        ),
        migrations.AlterModelOptions(
            name="customuser",
            options={"verbose_name": "অ্যাকাউন্ট", "verbose_name_plural": "অ্যাকাউন্ট"},
        ),
        migrations.AlterModelOptions(
            name="guardian",
            options={
                "ordering": ["name"],
                "verbose_name": "অভিভাবক",
                "verbose_name_plural": "অভিভাবক",
            },
        ),
        migrations.AlterModelOptions(
            name="student",
            options={
                "ordering": ["name"],
                "verbose_name": "শিক্ষার্থী",
                "verbose_name_plural": "শিক্ষার্থী",
            },
        ),
        migrations.AlterModelOptions(
            name="teacher",
            options={
                "ordering": ["name"],
                "verbose_name": "শিক্ষক",
                "verbose_name_plural": "শিক্ষক",
            },
        ),
        migrations.AddField(
            model_name="guardian",
            name="photo",
            field=models.ImageField(
                blank=True, upload_to="profiles", verbose_name="ছবি"
            ),
        ),
        migrations.AddField(
            model_name="student",
            name="discount_percent",
            field=models.PositiveSmallIntegerField(
                default=0,
                help_text="আর্থিকভাবে অসচ্ছল শিক্ষার্থীর জন্য। মাসিক বেতনে নিজে থেকেই বাদ যাবে।",
                validators=[django.core.validators.MaxValueValidator(100)],
                verbose_name="বেতন ছাড় (%)",
            ),
        ),
        migrations.AddField(
            model_name="student",
            name="joined_on",
            field=models.DateField(
                default=django.utils.timezone.localdate, verbose_name="ভর্তির তারিখ"
            ),
        ),
        migrations.AddField(
            model_name="student",
            name="needs_extra_care",
            field=models.BooleanField(
                default=False,
                help_text="দুর্বল শিক্ষার্থীদের আলাদা ব্যাচ/এক্সট্রা ক্লাসের তালিকার জন্য",
                verbose_name="এক্সট্রা ক্লাস দরকার",
            ),
        ),
        migrations.AddField(
            model_name="student",
            name="school_name",
            field=models.CharField(
                blank=True, max_length=150, verbose_name="স্কুল/কলেজ"
            ),
        ),
        migrations.AddField(
            model_name="student",
            name="status",
            field=models.CharField(
                choices=[("active", "নিয়মিত"), ("left", "কোচিং ছেড়েছে")],
                default="active",
                max_length=10,
                verbose_name="অবস্থা",
            ),
        ),
        migrations.AddField(
            model_name="student",
            name="subjects",
            field=models.ManyToManyField(
                blank=True,
                related_name="students",
                to="academics.subject",
                verbose_name="বিষয়",
            ),
        ),
        migrations.AddField(
            model_name="teacher",
            name="monthly_salary",
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=10, verbose_name="মাসিক সম্মানী"
            ),
        ),
        migrations.AddField(
            model_name="teacher",
            name="qualification",
            field=models.CharField(
                blank=True, max_length=200, verbose_name="শিক্ষাগত যোগ্যতা"
            ),
        ),
        migrations.AddField(
            model_name="teacher",
            name="show_on_website",
            field=models.BooleanField(default=False, verbose_name="ওয়েবসাইটে দেখান"),
        ),
        migrations.AlterField(
            model_name="customuser",
            name="email",
            field=models.EmailField(max_length=354, unique=True, verbose_name="ইমেইল"),
        ),
        migrations.AlterField(
            model_name="customuser",
            name="phone_number",
            field=models.CharField(
                blank=True,
                db_index=True,
                max_length=15,
                null=True,
                verbose_name="মোবাইল নম্বর",
            ),
        ),
        migrations.AlterField(
            model_name="customuser",
            name="role",
            field=models.CharField(
                choices=[
                    ("student", "শিক্ষার্থী"),
                    ("teacher", "শিক্ষক"),
                    ("guardian", "অভিভাবক"),
                    ("manager", "পরিচালক"),
                ],
                max_length=10,
                verbose_name="ভূমিকা",
            ),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="children",
            field=models.ManyToManyField(
                blank=True,
                related_name="guardians",
                to="users.student",
                verbose_name="সন্তান",
            ),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, verbose_name="তৈরি হয়েছে"),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="extra_phone",
            field=models.CharField(
                blank=True, max_length=50, verbose_name="অতিরিক্ত মোবাইল"
            ),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="is_approved",
            field=models.BooleanField(default=False, verbose_name="অনুমোদিত"),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="name",
            field=models.CharField(
                blank=True, max_length=170, verbose_name="পূর্ণ নাম"
            ),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="present_address",
            field=models.CharField(blank=True, max_length=150, verbose_name="ঠিকানা"),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="profile_completed",
            field=models.BooleanField(default=False, verbose_name="প্রোফাইল পূর্ণ"),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="updated_at",
            field=models.DateTimeField(auto_now=True, verbose_name="হালনাগাদ"),
        ),
        migrations.AlterField(
            model_name="guardian",
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                to=settings.AUTH_USER_MODEL,
                verbose_name="অ্যাকাউন্ট",
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, verbose_name="তৈরি হয়েছে"),
        ),
        migrations.AlterField(
            model_name="student",
            name="guardian_email",
            field=models.EmailField(
                blank=True, max_length=100, verbose_name="অভিভাবকের ইমেইল"
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="guardian_phone",
            field=models.CharField(max_length=15, verbose_name="অভিভাবকের মোবাইল"),
        ),
        migrations.AlterField(
            model_name="student",
            name="guardian_phone_verified",
            field=models.BooleanField(
                default=False, verbose_name="অভিভাবকের মোবাইল যাচাই হয়েছে"
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="is_approved",
            field=models.BooleanField(default=False, verbose_name="অনুমোদিত"),
        ),
        migrations.AlterField(
            model_name="student",
            name="name",
            field=models.CharField(
                blank=True, max_length=170, verbose_name="পূর্ণ নাম"
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="phone",
            field=models.CharField(
                blank=True, max_length=15, verbose_name="শিক্ষার্থীর মোবাইল"
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="photo",
            field=models.ImageField(
                blank=True, upload_to="profiles", verbose_name="ছবি"
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="profile_completed",
            field=models.BooleanField(default=False, verbose_name="প্রোফাইল পূর্ণ"),
        ),
        migrations.AlterField(
            model_name="student",
            name="student_id",
            field=models.PositiveIntegerField(
                blank=True, null=True, unique=True, verbose_name="শিক্ষার্থী আইডি"
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="updated_at",
            field=models.DateTimeField(auto_now=True, verbose_name="হালনাগাদ"),
        ),
        migrations.AlterField(
            model_name="student",
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                to=settings.AUTH_USER_MODEL,
                verbose_name="অ্যাকাউন্ট",
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="background",
            field=models.CharField(
                choices=[
                    ("science", "বিজ্ঞান"),
                    ("commerce", "ব্যবসায় শিক্ষা"),
                    ("arts", "মানবিক"),
                ],
                default="science",
                max_length=20,
                verbose_name="বিভাগ",
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, verbose_name="তৈরি হয়েছে"),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="extra_phone",
            field=models.CharField(
                blank=True, max_length=50, verbose_name="অতিরিক্ত মোবাইল"
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="is_approved",
            field=models.BooleanField(default=False, verbose_name="অনুমোদিত"),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="name",
            field=models.CharField(
                blank=True, max_length=170, verbose_name="পূর্ণ নাম"
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="permanent_address",
            field=models.CharField(
                blank=True, max_length=150, verbose_name="স্থায়ী ঠিকানা"
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="photo",
            field=models.ImageField(
                blank=True, upload_to="profiles", verbose_name="ছবি"
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="present_address",
            field=models.CharField(
                blank=True, max_length=150, verbose_name="বর্তমান ঠিকানা"
            ),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="profile_completed",
            field=models.BooleanField(default=False, verbose_name="প্রোফাইল পূর্ণ"),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="updated_at",
            field=models.DateTimeField(auto_now=True, verbose_name="হালনাগাদ"),
        ),
        migrations.AlterField(
            model_name="teacher",
            name="user",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                to=settings.AUTH_USER_MODEL,
                verbose_name="অ্যাকাউন্ট",
            ),
        ),
    ]
