from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

from apps.academics.models import Subject
from apps.core.forms import BDPhoneField, StyledFormMixin

from .models import CustomUser, Guardian, Student, Teacher


def _email_is_taken(email, exclude_pk=None):
    return CustomUser.objects.filter(email__iexact=email).exclude(pk=exclude_pk).exists()


class LoginForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="ইমেইল বা মোবাইল নম্বর")
    error_messages = {
        "invalid_login": "ইমেইল/মোবাইল বা পাসওয়ার্ড মিলছে না। আবার দেখে লিখুন।",
        "inactive": "এই অ্যাকাউন্টটি বন্ধ আছে। অফিসে যোগাযোগ করুন।",
    }


class RegistrationForm(StyledFormMixin, UserCreationForm):
    phone_number = BDPhoneField(label="মোবাইল নম্বর")

    class Meta:
        model = CustomUser
        fields = ["email", "phone_number"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if _email_is_taken(email):
            raise forms.ValidationError("এই ইমেইল দিয়ে আগেই অ্যাকাউন্ট খোলা হয়েছে। লগইন করুন।")
        return email


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    pass


class RequiredFieldsMixin:
    required_fields = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.required_fields:
            self.fields[name].required = True


# --- First-time profile, filled by the person --------------------------------
class StudentProfileForm(RequiredFieldsMixin, StyledFormMixin, forms.ModelForm):
    guardian_phone = BDPhoneField(label="অভিভাবকের মোবাইল")
    phone = BDPhoneField(label="তোমার মোবাইল", required=False)
    required_fields = ("name", "class_level", "shift")

    class Meta:
        model = Student
        fields = ["name", "school_name", "class_level", "shift", "guardian_phone", "phone", "guardian_email", "photo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["class_level"].queryset = self.fields["class_level"].queryset.filter(is_active=True)


class TeacherProfileForm(RequiredFieldsMixin, StyledFormMixin, forms.ModelForm):
    extra_phone = BDPhoneField(label="অতিরিক্ত মোবাইল", required=False)
    required_fields = ("name", "present_address")

    class Meta:
        model = Teacher
        fields = [
            "name", "background", "qualification", "present_address", "permanent_address", "extra_phone", "photo",
        ]


class GuardianProfileForm(RequiredFieldsMixin, StyledFormMixin, forms.ModelForm):
    """Links the first child. Student ID and the phone on file must both match."""

    extra_phone = BDPhoneField(label="অতিরিক্ত মোবাইল", required=False)
    child_id = forms.IntegerField(label="সন্তানের শিক্ষার্থী আইডি", help_text="সন্তানের আইডি কার্ডে লেখা আছে।")
    child_guardian_phone = BDPhoneField(
        label="ভর্তির সময় দেওয়া অভিভাবকের মোবাইল", help_text="আইডির সাথে এই নম্বর মিলিয়ে দেখা হবে।"
    )
    required_fields = ("name",)

    class Meta:
        model = Guardian
        fields = ["name", "present_address", "extra_phone", "photo"]

    def clean(self):
        data = super().clean()
        child_id, phone = data.get("child_id"), data.get("child_guardian_phone")
        if child_id and phone:
            self.child = Student.objects.filter(student_id=child_id, guardian_phone=phone).first()
            if self.child is None:
                raise forms.ValidationError("এই আইডি ও মোবাইল নম্বরে কোনো শিক্ষার্থী পাওয়া যায়নি। কার্ড দেখে আবার লিখুন।")
        return data

    def save(self, commit=True):
        guardian = super().save(commit)
        guardian.children.add(self.child)
        return guardian


class SubjectChoiceForm(forms.Form):
    subjects = forms.ModelMultipleChoiceField(
        label="বিষয়", queryset=Subject.objects.none(), widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "অন্তত একটি বিষয় বেছে নাও।"},
    )

    def __init__(self, *args, student, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subjects"].queryset = student.class_level.subjects.all()


PROFILE_FORMS = {
    CustomUser.Role.STUDENT: StudentProfileForm,
    CustomUser.Role.TEACHER: TeacherProfileForm,
    CustomUser.Role.GUARDIAN: GuardianProfileForm,
}


# --- Later edits by the person: nothing the office decides ---------------------
class StudentSelfEditForm(StyledFormMixin, forms.ModelForm):
    phone = BDPhoneField(label="মোবাইল", required=False)

    class Meta:
        model = Student
        fields = ["name", "school_name", "phone", "guardian_email", "photo"]


class GuardianSelfEditForm(StyledFormMixin, forms.ModelForm):
    extra_phone = BDPhoneField(label="অতিরিক্ত মোবাইল", required=False)

    class Meta:
        model = Guardian
        fields = ["name", "present_address", "extra_phone", "photo"]


SELF_EDIT_FORMS = {
    CustomUser.Role.STUDENT: StudentSelfEditForm,
    CustomUser.Role.TEACHER: TeacherProfileForm,
    CustomUser.Role.GUARDIAN: GuardianSelfEditForm,
}


# --- Office forms --------------------------------------------------------------
class SeatCheckMixin:
    """A student can only be put in a batch that still has a seat."""

    def clean_batch(self):
        batch = self.cleaned_data.get("batch")
        if batch and batch.seats_left(excluding=self.instance) < 1:
            raise forms.ValidationError("এই ব্যাচে আর আসন খালি নেই। অন্য ব্যাচ দিন।")
        return batch


class StudentOfficeForm(SeatCheckMixin, RequiredFieldsMixin, StyledFormMixin, forms.ModelForm):
    guardian_phone = BDPhoneField(label="অভিভাবকের মোবাইল")
    phone = BDPhoneField(label="শিক্ষার্থীর মোবাইল", required=False)
    required_fields = ("name", "class_level", "subjects")

    class Meta:
        model = Student
        fields = [
            "name", "photo", "school_name", "class_level", "batch", "subjects", "phone", "guardian_phone",
            "guardian_phone_verified", "guardian_email", "joined_on", "discount_percent", "needs_extra_care",
            "status", "is_approved",
        ]
        widgets = {"subjects": forms.CheckboxSelectMultiple}

    def clean(self):
        data = super().clean()
        if data.get("is_approved") and data.get("status") == Student.Status.ACTIVE and not data.get("batch"):
            self.add_error("batch", "অনুমোদনের আগে একটি ব্যাচ দিন।")
        class_level = data.get("class_level")
        if class_level and data.get("subjects") is not None:
            extra = set(data["subjects"]) - set(class_level.subjects.all())
            if extra:
                self.add_error("subjects", "এই শ্রেণিতে নেই: " + ", ".join(sorted(s.name for s in extra)))
        return data


class StudentAdmissionForm(StudentOfficeForm):
    """Desk admission, including the login."""

    login_email = forms.EmailField(
        label="লগইন ইমেইল", required=False, help_text="না থাকলে খালি রাখুন; মোবাইল নম্বর দিয়ে লগইন হবে।"
    )
    required_fields = ("name", "class_level", "batch", "subjects")
    field_order = ["name", "login_email"]

    class Meta(StudentOfficeForm.Meta):
        fields = [
            f for f in StudentOfficeForm.Meta.fields
            if f not in ("status", "is_approved", "guardian_phone_verified")
        ]

    def clean_login_email(self):
        email = self.cleaned_data["login_email"].lower()
        if email and _email_is_taken(email):
            raise forms.ValidationError("এই ইমেইল দিয়ে আগেই অ্যাকাউন্ট আছে।")
        return email

    @property
    def login_phone(self):
        return self.cleaned_data["phone"] or self.cleaned_data["guardian_phone"]


class StudentApprovalForm(SeatCheckMixin, StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Student
        fields = ["batch"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["batch"].required = True


class TeacherOfficeForm(TeacherProfileForm):
    class Meta(TeacherProfileForm.Meta):
        fields = [*TeacherProfileForm.Meta.fields, "monthly_salary", "show_on_website", "is_approved"]


class GuardianOfficeForm(GuardianSelfEditForm):
    class Meta(GuardianSelfEditForm.Meta):
        fields = [*GuardianSelfEditForm.Meta.fields, "children", "is_approved"]
