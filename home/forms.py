from ckeditor.widgets import CKEditorWidget
from django import forms
from django.contrib.auth.forms import PasswordChangeForm as BasePasswordChangeForm
from django.contrib.auth.forms import PasswordResetForm as BasePasswordResetForm
from django.contrib.auth.forms import SetPasswordForm as BaseSetPasswordForm
from django.contrib.auth.forms import UserCreationForm
from django.utils.html import linebreaks

from attendance.models import AbsenceNote
from core.schedule import WEEKDAYS
from core.validators import clean_bd_phone
from fees.models import Expense, Fee, Payment, TeacherPayment
from users.models import (
    ApplyForLeave,
    Batch,
    ClassWithSubject,
    CreateExam,
    CustomUser,
    Guardian,
    HomeWork,
    HomeWorkSubmission,
    MakeBatch,
    MarksOfStudent,
    MessageForStudent,
    MessageForTeacher,
    NoteAndSheet,
    NoticeForStudent,
    QuizCategory,
    Student,
    StudetFeedback,
    Subjects,
    Teacher,
)
from website.models import Announcement, ContactMessage


class StyledFormMixin:
    """CSS class, placeholder, date pickers and phone checks for every form, in one place."""

    css_class = "field-input"
    placeholders = {}
    required_fields = ()
    phone_fields = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field, forms.DateTimeField):
                field.widget = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")
            elif isinstance(field, forms.DateField):
                field.widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = min(int(field.widget.attrs.get("rows", 4)), 6)
            if isinstance(field.widget, (forms.CheckboxInput, forms.RadioSelect, forms.CheckboxSelectMultiple)):
                continue
            field.widget.attrs.setdefault("class", self.css_class)
            if name in self.placeholders:
                field.widget.attrs["placeholder"] = self.placeholders[name]
            if name in self.phone_fields:
                field.widget.attrs["inputmode"] = "tel"
        for name in self.required_fields:
            self.fields[name].required = True

    def _clean_fields(self):
        super()._clean_fields()
        for name in self.phone_fields:
            if self.cleaned_data.get(name):
                try:
                    self.cleaned_data[name] = clean_bd_phone(self.cleaned_data[name])
                except forms.ValidationError as error:
                    self.add_error(name, error)


# ------------------------------- Registration -------------------------------
class CommonRegistrationForm(StyledFormMixin, UserCreationForm):
    css_class = "form__input"
    required_fields = phone_fields = ("phone_number",)
    placeholders = {
        "email": "আপনার ইমেইল লিখুন",
        "phone_number": "আপনার ফোন নম্বার দিন",
        "password1": "পাসওয়ার্ড সেট করুন",
        "password2": "পুনরায় পাসওয়ার্ড নিশ্চিত করুন",
    }

    class Meta:
        model = CustomUser
        fields = ["email", "phone_number"]
        labels = {"email": "ইমেইল", "phone_number": "মোবাইল নম্বর"}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("এই ইমেইল দিয়ে আগেই অ্যাকাউন্ট খোলা হয়েছে। লগইন করুন।")
        return email


class StudentForm(StyledFormMixin, forms.ModelForm):
    css_class = "form__input"
    required_fields = ("s_name", "class_subjects", "shift")
    phone_fields = ("guardian_phone", "s_phone")

    class Meta:
        model = Student
        fields = ("s_name", "guardian_phone", "s_phone", "guardian_email", "class_subjects", "shift")
        labels = {
            "s_name": "শিক্ষার্থীর সম্পূর্ণ নাম",
            "guardian_phone": "অভিভাবকের মোবাইল নাম্বার",
            "s_phone": "আপনার মোবাইল নাম্বার",
            "guardian_email": "অভিভাবকের ইমেইল",
            "class_subjects": "যে ক্লাসে ভর্তি হবেন",
            "shift": "যে শিফটে ভর্তি হবেন",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["class_subjects"].queryset = ClassWithSubject.objects.filter(is_open=True)


class TeacherForm(StyledFormMixin, forms.ModelForm):
    css_class = "form__input"
    required_fields = ("t_name", "teacher_background", "t_present_adress", "t_permnt_adress")
    phone_fields = ("t_extra_phone",)

    class Meta:
        model = Teacher
        fields = ("t_name", "teacher_background", "qualification", "t_present_adress", "t_permnt_adress", "t_extra_phone")
        labels = {
            "t_name": "সম্পূর্ণ নাম",
            "teacher_background": "ব্যাকগ্রাউন্ড",
            "t_present_adress": "বর্তমান ঠিকানা",
            "t_permnt_adress": "স্থায়ী ঠিকানা",
            "t_extra_phone": "বাড়তি মোবাইল নাম্বার",
        }


class ChildLinkMixin(forms.Form):
    """Adds a child by student ID. The guardian phone on file must match too."""

    child_id = forms.IntegerField(label="সন্তানের শিক্ষার্থী আইডি")
    child_phone = forms.CharField(label="ভর্তির সময় দেওয়া অভিভাবকের মোবাইল")

    def clean(self):
        data = super().clean()
        if data.get("child_id") and data.get("child_phone"):
            self.child = Student.objects.filter(s_id=data["child_id"], guardian_phone=data["child_phone"]).first()
            if self.child is None:
                raise forms.ValidationError("এই আইডি ও মোবাইল নাম্বারে কোনো শিক্ষার্থী পাওয়া যায়নি।")
        return data


class GuardianForm(StyledFormMixin, ChildLinkMixin, forms.ModelForm):
    css_class = "form__input"
    phone_fields = ("child_phone", "extra_phone_no")

    class Meta:
        model = Guardian
        fields = ("g_name", "present_adress", "extra_phone_no")
        labels = {"g_name": "আপনার নাম", "present_adress": "ঠিকানা", "extra_phone_no": "বাড়তি মোবাইল নাম্বার"}

    def save(self, commit=True):
        guardian = super().save(commit)
        guardian.children.add(self.child)
        return guardian


# ------------------------------- Profile -------------------------------
class TeacherProfileForm(StyledFormMixin, forms.ModelForm):
    phone_fields = ("t_extra_phone",)

    class Meta:
        model = Teacher
        fields = ["t_name", "profile_pic", "teacher_background", "qualification", "t_present_adress",
                  "t_permnt_adress", "t_extra_phone"]
        labels = {**TeacherForm.Meta.labels, "profile_pic": "আপনার ছবি"}
        widgets = {"profile_pic": forms.FileInput}


class StudentEditForm(StyledFormMixin, forms.ModelForm):
    required_fields = ("s_name",)
    phone_fields = ("s_phone",)

    class Meta:
        model = Student
        fields = ["s_name", "s_phone", "guardian_email", "profile_pic"]
        labels = {"s_name": "সম্পূর্ণ নাম", "profile_pic": "তোমার ছবি", "s_phone": "তোমার মোবাইল নাম্বার",
                  "guardian_email": "অভিভাবকের ইমেইল"}
        widgets = {"profile_pic": forms.FileInput}


class GuardianEditForm(StyledFormMixin, forms.ModelForm):
    phone_fields = ("extra_phone_no",)

    class Meta(GuardianForm.Meta):
        pass


class PassChangeForm(StyledFormMixin, BasePasswordChangeForm):
    pass


class ForgotForm(StyledFormMixin, BasePasswordResetForm):
    placeholders = {"email": "যে ইমেইল দিয়ে অ্যাকাউন্ট খুলেছেন"}


class NewPasswordForm(StyledFormMixin, BaseSetPasswordForm):
    pass


PROFILE_FORMS = {"student": StudentEditForm, "teacher": TeacherProfileForm, "guardian": GuardianEditForm}


# ------------------------------- Teacher -------------------------------
class TeachingFormMixin(StyledFormMixin):
    """Only the classes, batches and subjects this teacher really teaches, checked together."""

    class_field = "for_class"

    def __init__(self, *args, teacher, **kwargs):
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        self.slots = MakeBatch.objects.filter(teacher=teacher)
        self.fields[self.class_field].queryset = ClassWithSubject.objects.filter(makebatch__in=self.slots).distinct()
        self.fields["subject"].queryset = Subjects.objects.filter(makebatch__in=self.slots).distinct()
        if "batch" in self.fields:
            self.fields["batch"].queryset = Batch.objects.filter(makebatch__in=self.slots).distinct()
        for name in (self.class_field, "subject"):
            self.fields[name].required = True

    def clean(self):
        data = super().clean()
        chosen = {"class_name": data.get(self.class_field), "subject": data.get("subject")}
        if "batch" in self.fields:
            chosen["batch"] = data.get("batch")
        if all(chosen.values()) and not self.slots.filter(**chosen).exists():
            raise forms.ValidationError("রুটিন অনুযায়ী আপনি এই শ্রেণী, ব্যাচ ও বিষয় একসাথে পড়ান না।")
        return data

    def save(self, commit=True):
        self.instance.teacher = self.teacher
        return super().save(commit)


TEACHING_LABELS = {"title": "শিরোনাম", "for_class": "শ্রেণী", "batch": "ব্যাচ", "subject": "বিষয়"}


class HomeWorkForm(TeachingFormMixin, forms.ModelForm):
    class Meta:
        model = HomeWork
        fields = ["title", "hw_detail", "last_day_of_submit", "for_class", "batch", "subject"]
        labels = {**TEACHING_LABELS, "hw_detail": "বিস্তারিত", "last_day_of_submit": "জমা দেওয়ার শেষ দিন"}
        widgets = {"hw_detail": CKEditorWidget}


class NoteAndSheetForm(TeachingFormMixin, forms.ModelForm):
    class Meta:
        model = NoteAndSheet
        fields = ["title", "for_class", "batch", "subject", "upload_note"]
        labels = {**TEACHING_LABELS, "upload_note": "ফাইল"}


class QuizForm(TeachingFormMixin, forms.ModelForm):
    class_field = "class_name"
    required_fields = ("start_from",)
    placeholders = {"name": "যেমন: সিটি-০১, অধ্যায়-০১"}

    class Meta:
        model = QuizCategory
        fields = ["name", "class_name", "subject", "duration", "start_from", "end_at"]
        labels = {"name": "কুইজের নাম", "class_name": "শ্রেণী", "subject": "বিষয়", "duration": "সময় (মিনিট)",
                  "start_from": "শুরুর তারিখ ও সময়", "end_at": "শেষ তারিখ ও সময়"}

    def clean(self):
        data = super().clean()
        if data.get("start_from") and data.get("end_at") and data["end_at"] <= data["start_from"]:
            self.add_error("end_at", "শেষ সময় শুরুর পরে হতে হবে।")
        return data


class QuestionForm(StyledFormMixin, forms.Form):
    """One question with up to six options; ``options`` and ``correct`` come out checked."""

    ques_name = forms.CharField(label="প্রশ্ন", max_length=400)
    mark = forms.IntegerField(label="এই প্রশ্নের মান", min_value=1, max_value=100, initial=1)

    def __init__(self, *args, options=4, **kwargs):
        self.count = min(max(options, 2), 6)
        super().__init__(*args, **kwargs)
        for i in range(self.count):
            self.fields[f"answer_{i}"] = forms.CharField(
                max_length=150, required=i < 2,
                widget=forms.TextInput(attrs={"class": "field-input", "placeholder": f"উত্তর {i + 1}"}),
            )
        self.fields["correct_answer"] = forms.TypedChoiceField(
            coerce=int, choices=[(i, i) for i in range(self.count)],
            error_messages={"required": "কোন উত্তরটি সঠিক তা বেছে দিন।"},
        )

    def option_rows(self):
        return [(i, self[f"answer_{i}"]) for i in range(self.count)]

    def clean(self):
        data = super().clean()
        options = [data.get(f"answer_{i}", "") for i in range(self.count)]
        correct = data.get("correct_answer")
        if correct is not None and not options[correct]:
            self.add_error("correct_answer", "যে উত্তরটি সঠিক বলেছেন সেই ঘরটি খালি।")
        filled = [o for o in options if o]
        if len(set(filled)) != len(filled):
            raise forms.ValidationError("দুটি উত্তর একই হয়ে গেছে।")
        data["options"] = [(text, i == correct) for i, text in enumerate(options) if text]
        return data


class MarkSheetForm(StyledFormMixin, forms.Form):
    """One mark box per student, saved together. An empty box means no mark."""

    def __init__(self, *args, students, exam, subject, **kwargs):
        self.students, self.exam, self.subject = list(students), exam, subject
        super().__init__(*args, **kwargs)
        self.saved = {m.std_id: m for m in MarksOfStudent.objects.filter(
            exam_type=exam, subject=subject.name, std__in=self.students
        ).select_related("exam_type")}
        for student in self.students:
            old = self.saved.get(student.pk)
            self.fields[f"m{student.pk}"] = forms.DecimalField(
                min_value=0, max_value=exam.out_of, max_digits=6, decimal_places=2, required=False,
                initial=old.mark.normalize().__format__("f") if old else None,
                widget=forms.NumberInput(attrs={
                    "class": "field-input", "step": "any", "aria-label": f"{student} এর মার্ক",
                }),
            )

    def rows(self):
        return [(s, self[f"m{s.pk}"], self.saved.get(s.pk)) for s in self.students]

    def save(self):
        for student in self.students:
            mark, key = self.cleaned_data[f"m{student.pk}"], {
                "exam_type": self.exam, "subject": self.subject.name, "std": student,
            }
            if mark is None:
                MarksOfStudent.objects.filter(**key).delete()
            else:
                MarksOfStudent.objects.update_or_create(**key, defaults={"mark": mark, "batch": student.batch})


class NoticeForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = NoticeForStudent
        fields = ["batch", "student", "notice", "notice_last_for"]
        labels = {
            "batch": "পুরো ব্যাচকে দিতে চাইলে ব্যাচ", "student": "অথবা একজন শিক্ষার্থী", "notice": "নোটিশ লিখুন",
            "notice_last_for": "যত তারিখ পর্যন্ত দেখাবে",
        }

    def __init__(self, *args, teacher, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.teacher = teacher
        self.fields["batch"].queryset = Batch.objects.filter(makebatch__teacher=teacher).distinct()
        self.fields["student"].queryset = Student.objects.of_teacher(teacher)

    def clean(self):
        data = super().clean()
        if bool(data.get("batch")) == bool(data.get("student")):
            raise forms.ValidationError("হয় একটি ব্যাচ, নয়তো একজন শিক্ষার্থী বেছে নিন।")
        return data


class ApplyLeaveForm(StyledFormMixin, forms.ModelForm):
    required_fields = ("from_date", "to_date")

    class Meta:
        model = ApplyForLeave
        fields = ["reason_for_apply", "from_date", "to_date", "description", "attachment"]
        labels = {"reason_for_apply": "ছুটির কারণ", "from_date": "কবে থেকে", "to_date": "কবে পর্যন্ত",
                  "description": "বিস্তারিত", "attachment": "কাগজপত্র"}
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def clean(self):
        data = super().clean()
        if data.get("from_date") and data.get("to_date") and data["to_date"] < data["from_date"]:
            self.add_error("to_date", "শেষ তারিখ শুরুর আগে হতে পারে না।")
        return data


# ------------------------------- Student -------------------------------
class SubmissionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = HomeWorkSubmission
        fields = ["answer", "file"]
        widgets = {"answer": forms.Textarea(attrs={"rows": 6}), "file": forms.FileInput}

    def clean(self):
        data = super().clean()
        if not data.get("answer") and not data.get("file"):
            raise forms.ValidationError("উত্তর লিখো অথবা খাতার ছবি দাও।")
        return data


class FeedbackForm(StyledFormMixin, forms.ModelForm):
    required_fields = ("rate_us",)

    class Meta:
        model = StudetFeedback
        fields = ["report", "rate_us", "may_publish"]


class AbsenceForm(StyledFormMixin, forms.ModelForm):
    """Leave of a student. ``student`` and ``user`` come from the page, not from the form."""

    class Meta:
        model = AbsenceNote
        fields = ["from_date", "to_date", "reason"]


# ------------------------------- Office -------------------------------
class StudentOfficeForm(StyledFormMixin, forms.ModelForm):
    """Edit a student, and with ``login_phone`` admit a new one at the desk."""

    required_fields = ("s_name", "class_subjects", "batch", "your_subjects")
    phone_fields = ("guardian_phone", "s_phone")

    class Meta:
        model = Student
        fields = ["s_name", "guardian_phone", "s_phone", "guardian_email", "class_subjects", "shift", "batch",
                  "discount_percent", "your_subjects", "needs_extra_class", "guardian_phone_is_verified"]
        labels = {"s_name": "শিক্ষার্থীর নাম", "guardian_phone": "অভিভাবকের মোবাইল", "s_phone": "শিক্ষার্থীর মোবাইল",
                  "guardian_email": "অভিভাবকের ইমেইল", "class_subjects": "শ্রেণী", "shift": "শিফট", "batch": "ব্যাচ",
                  "guardian_phone_is_verified": "অভিভাবকের মোবাইল যাচাই করা হয়েছে"}
        widgets = {"your_subjects": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        batches = Batch.objects.select_related("shift")
        self.fields["batch"].choices = [("", "---------")] + [
            (b.pk, f"{b} ({b.seats_left(without=self.instance)}টি খালি)") for b in batches
        ]

    def clean(self):
        data = super().clean()
        level, subjects = data.get("class_subjects"), data.get("your_subjects")
        if level and subjects:
            wrong = subjects.exclude(pk__in=level.subjects.all())
            if wrong:
                self.add_error("your_subjects", f"{level} শ্রেণীতে নেই: {', '.join(map(str, wrong))}")
        if data.get("batch") and not data.get("shift"):
            data["shift"] = data["batch"].shift
        return data


class AdmitForm(StudentOfficeForm):
    login_phone = forms.CharField(label="লগইনের মোবাইল", max_length=20, help_text="এই নম্বর দিয়ে শিক্ষার্থী লগইন করবে")
    email = forms.EmailField(label="ইমেইল", required=False)
    phone_fields = ("login_phone", "guardian_phone", "s_phone")
    field_order = ["s_name", "login_phone", "guardian_phone", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if email and CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("এই ইমেইল দিয়ে আগেই অ্যাকাউন্ট আছে।")
        return email


class RoutineForm(StyledFormMixin, forms.ModelForm):
    required_fields = ("subject", "teacher", "start_class", "end_class")
    days = forms.TypedMultipleChoiceField(
        label="বার", choices=WEEKDAYS, coerce=int, required=False, widget=forms.CheckboxSelectMultiple,
        help_text="কোনো বার না দিলে প্রতিদিন ধরা হবে",
    )

    class Meta:
        model = MakeBatch
        fields = ["class_name", "batch", "subject", "teacher", "start_class", "end_class", "days"]
        labels = {"class_name": "শ্রেণী", "batch": "ব্যাচ", "subject": "বিষয়", "teacher": "শিক্ষক",
                  "start_class": "শুরু", "end_class": "শেষ"}
        widgets = {name: forms.TimeInput(attrs={"type": "time"}, format="%H:%M") for name in ("start_class", "end_class")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = Teacher.objects.filter(t_approval=True)


class ExamForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = CreateExam
        fields = ["exam_name", "out_of", "exam_date"]
        labels = {"exam_name": "পরীক্ষার নাম", "out_of": "প্রতি বিষয়ে পূর্ণমান"}


class PaymentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "method", "transaction_id", "paid_on"]


class ClassFeeForm(StyledFormMixin, forms.ModelForm):
    """One extra fee for a whole class, such as an exam fee."""

    level = forms.ModelChoiceField(ClassWithSubject.objects.filter(is_open=True), label="শ্রেণী")
    field_order = ["level", "kind", "month", "amount", "last_date"]

    class Meta:
        model = Fee
        fields = ["kind", "month", "amount", "last_date"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [c for c in Fee.KINDS if c[0] in ("exam", "other")]

    def save(self):
        data = self.cleaned_data
        students = Student.objects.active().filter(class_subjects=data.pop("level"))
        return len([Fee.objects.create(student=student, **data) for student in students])


class MonthlyFeeForm(StyledFormMixin, forms.Form):
    month = forms.DateField(label="কোন মাসের বেতন", input_formats=["%Y-%m"])
    last_date = forms.DateField(label="পরিশোধের শেষ তারিখ")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["month"].widget = forms.DateInput(attrs={"type": "month", "class": self.css_class}, format="%Y-%m")


class ExpenseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["title", "amount", "spent_on"]


class SalaryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = TeacherPayment
        fields = ["teacher", "month", "amount", "method", "paid_on"]


class AnnouncementForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["title", "audience", "date", "last_date", "body", "is_pinned"]


class SendMessageForm(StyledFormMixin, forms.Form):
    """A private message to one person, or the same one to a whole batch."""

    student = forms.ModelChoiceField(Student.objects.none(), label="শিক্ষার্থী", required=False)
    batch = forms.ModelChoiceField(Batch.objects.select_related("shift"), label="অথবা পুরো ব্যাচ", required=False)
    teacher = forms.ModelChoiceField(Teacher.objects.none(), label="অথবা শিক্ষক", required=False)
    headline = forms.CharField(label="শিরোনাম", max_length=250)
    description = forms.CharField(label="বার্তা", max_length=4000, widget=forms.Textarea, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.active().order_by("s_name")
        self.fields["teacher"].queryset = Teacher.objects.filter(t_approval=True)

    def clean(self):
        data = super().clean()
        if sum(bool(data.get(name)) for name in ("student", "batch", "teacher")) != 1:
            raise forms.ValidationError("একজন শিক্ষার্থী, একটি ব্যাচ অথবা একজন শিক্ষক: যেকোনো একটি বেছে নিন।")
        return data

    def save(self):
        """Returns how many people got it."""
        data = self.cleaned_data
        text = {"headline": data["headline"], "description": linebreaks(data["description"], autoescape=True)}
        if data["teacher"]:
            MessageForTeacher.objects.create(message_for=data["teacher"], **text)
            return 1
        students = [data["student"]] if data["student"] else Student.objects.active().filter(batch=data["batch"])
        return len([MessageForStudent.objects.create(message_for=student, **text) for student in students])


# ------------------------------- Website -------------------------------
class ContactForm(StyledFormMixin, forms.ModelForm):
    """``website`` is a trap: people never see it, bots fill it."""

    website = forms.CharField(required=False)
    phone_fields = ("phone",)
    placeholders = {"name": "আপনার নাম", "email": "ঈমেইল (না দিলেও হবে)", "phone": "মোবাইল নং",
                    "subject": "যে বিষয়ে বলবেন", "message": "আপনার কথা"}

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "subject", "message"]
