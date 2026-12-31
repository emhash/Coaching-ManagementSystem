from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count, Q
from django.utils import timezone

from core.schedule import WEEKDAYS
from fees.services import make_admission_fee

from .models import (
    Answer,
    ApplyForLeave,
    Batch,
    ClassWithSubject,
    CreateExam,
    CustomUser,
    ExamSchedule,
    Guardian,
    HomeWork,
    HomeWorkSubmission,
    MakeBatch,
    MarksOfStudent,
    MessageForStudent,
    MessageForTeacher,
    NoteAndSheet,
    NoticeForStudent,
    Question,
    QuizAttempt,
    QuizCategory,
    Shift,
    Student,
    StudetFeedback,
    Subjects,
    Teacher,
)


# ------------------------------- Accounts -------------------------------
class NewUserForm(UserCreationForm):
    class Meta:
        model = CustomUser
        fields = ('email', 'phone_number', 'role')


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Based on Django's UserAdmin: passwords are hashed and can be reset from here."""

    add_form = NewUserForm
    ordering = ('-date_joined',)
    list_display = ('email', 'phone_number', 'role', 'is_active', 'is_staff', 'date_joined')
    list_filter = ('role', 'is_active', 'is_staff', 'date_joined')
    search_fields = ('email', 'phone_number')
    fieldsets = (
        (None, {'fields': ('email', 'password', 'phone_number', 'role')}),
        ('অনুমতি', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
    )
    add_fieldsets = ((None, {'fields': ('email', 'phone_number', 'role', 'password1', 'password2')}),)


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ('t_name', 'user', 'teacher_background', 't_approval', 'monthly_salary', 'show_on_website')
    list_editable = ('t_approval', 'show_on_website')
    list_filter = ('t_approval', 'teacher_background', 'created_at')
    list_select_related = ('user',)
    search_fields = ('user__email', 't_name')
    autocomplete_fields = ('user',)


@admin.register(Guardian)
class GuardianAdmin(admin.ModelAdmin):
    list_display = ('g_name', 'user', 'child_names', 'g_approval', 'created_at')
    list_editable = ('g_approval',)
    list_filter = ('g_approval', 'created_at')
    list_select_related = ('user',)
    search_fields = ('user__email', 'g_name')
    autocomplete_fields = ('user', 'children')

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('children')

    @admin.display(description='সন্তান')
    def child_names(self, guardian):
        return ', '.join(str(c) for c in guardian.children.all())


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('s_name', 's_id', 'class_subjects', 'batch', 'guardian_phone', 'guardian_phone_is_verified',
                    's_approval', 'is_active')
    list_filter = ('s_approval', 'is_active', 'class_subjects', 'batch', 'needs_extra_class',
                   'guardian_phone_is_verified', 'created_at')
    list_select_related = ('class_subjects', 'batch__shift')
    search_fields = ('user__email', 's_name', 's_id', 'guardian_phone')
    autocomplete_fields = ('user',)
    filter_horizontal = ('your_subjects',)
    readonly_fields = ('s_id',)
    actions = ('approve',)
    fieldsets = (
        ('শিক্ষার্থী', {'fields': ('user', 's_id', 's_name', 'profile_pic', 's_phone', 'guardian_phone',
                                  'guardian_phone_is_verified', 'guardian_email')}),
        ('ভর্তি', {'fields': ('class_subjects', 'shift', 'batch', 'your_subjects', 's_approval', 'is_active',
                              'needs_extra_class', 'discount_percent')}),
        ('রেজিস্ট্রেশনের ধাপ', {'classes': ('collapse',), 'fields': ('basic_step_of_reg', 'choose_subjects')}),
    )

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        student = form.instance
        if student.your_subjects.exists() and not student.choose_subjects:
            student.choose_subjects = True
            student.save(update_fields=['choose_subjects'])
        if student.s_approval:
            make_admission_fee(student, timezone.localdate())

    @admin.action(description='নির্বাচিত শিক্ষার্থীদের অনুমোদন দিন')
    def approve(self, request, queryset):
        done = 0
        for student in queryset.filter(s_approval=False):
            student.s_approval = True
            try:
                student.clean()
            except forms.ValidationError as error:
                self.message_user(request, f"{student}: {' '.join(error.messages)}", messages.ERROR)
                continue
            student.save()
            make_admission_fee(student, timezone.localdate())
            done += 1
        if done:
            self.message_user(request, f"{done} জন অনুমোদিত হয়েছে।")


# ------------------------------- Classes and routine -------------------------------
@admin.register(ClassWithSubject)
class ClassWithSubjectAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'monthly_fee', 'admission_fee', 'is_open')
    list_editable = ('monthly_fee', 'admission_fee', 'is_open')
    filter_horizontal = ('subjects',)
    list_per_page = 30


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ('batch_name', 'shift', 'max_seat', 'taken', 'free')
    list_filter = ('shift',)

    def get_queryset(self, request):
        active = Q(student__s_approval=True, student__is_active=True)
        return super().get_queryset(request).select_related('shift').annotate(taken=Count('student', filter=active))

    @admin.display(description='ভর্তি আছে')
    def taken(self, batch):
        return batch.taken

    @admin.display(description='খালি আসন')
    def free(self, batch):
        return batch.max_seat - batch.taken


class MakeBatchForm(forms.ModelForm):
    days = forms.TypedMultipleChoiceField(
        label='বার', choices=WEEKDAYS, coerce=int, required=False, widget=forms.CheckboxSelectMultiple,
        help_text='কোনো বার না দিলে প্রতিদিন ধরা হবে',
    )


@admin.register(MakeBatch)
class MakeBatchAdmin(admin.ModelAdmin):
    form = MakeBatchForm
    list_display = ('class_name', 'batch', 'subject', 'teacher', 'day_names', 'start_class', 'end_class')
    list_filter = ('class_name', 'batch', 'teacher')
    list_select_related = ('batch__shift', 'class_name', 'subject', 'teacher')
    search_fields = ('batch__batch_name', 'class_name__s_class', 'subject__name', 'teacher__t_name')
    list_per_page = 20


# ------------------------------- Exams -------------------------------
@admin.register(CreateExam)
class CreateExamAdmin(admin.ModelAdmin):
    list_display = ('exam_name', 'out_of', 'exam_date', 'is_published')
    list_editable = ('is_published',)
    search_fields = ('exam_name',)


@admin.register(MarksOfStudent)
class MarksOfStudentAdmin(admin.ModelAdmin):
    list_display = ('std', 'subject', 'exam_type', 'mark', 'the_grade', 'batch')
    list_filter = ('exam_type', 'batch')
    list_select_related = ('std', 'exam_type', 'batch__shift')
    search_fields = ('std__s_name', 'student_id', 'subject')
    autocomplete_fields = ('std',)
    list_per_page = 20


# ------------------------------- Messages -------------------------------
@admin.register(MessageForTeacher, MessageForStudent)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('headline', 'message_for', 'upload_at', 'visited')
    list_filter = ('visited', 'upload_at')
    search_fields = ('headline',)
    autocomplete_fields = ('message_for',)
    readonly_fields = ('visited',)


@admin.register(ApplyForLeave)
class ApplyForLeaveAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'reason_for_apply', 'from_date', 'to_date', 'status', 'created_at')
    list_editable = ('status',)
    list_filter = ('status', 'teacher', 'created_at')
    exclude = ('uid',)
    list_per_page = 20


@admin.register(StudetFeedback)
class StudetFeedbackAdmin(admin.ModelAdmin):
    list_display = ('student', 'rate_us', 'report', 'may_publish', 'show_on_website')
    list_editable = ('show_on_website',)
    list_filter = ('rate_us', 'may_publish')
    readonly_fields = ('may_publish',)


# ------------------------------- Study material and quiz -------------------------------
@admin.register(NoteAndSheet, HomeWork)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ('title', 'for_class', 'batch', 'subject', 'teacher')
    list_filter = ('for_class', 'batch')
    list_select_related = ('for_class', 'batch__shift', 'subject', 'teacher')


class AnswerInline(admin.TabularInline):
    model = Answer
    exclude = ('uid',)
    extra = 4


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('ques_name', 'category', 'mark')
    exclude = ('uid', 'how_many_answer_for_this_ques')
    inlines = [AnswerInline]


@admin.register(QuizCategory)
class QuizCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'class_name', 'subject', 'teacher', 'start_from', 'end_at')
    exclude = ('uid',)


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'quiz', 'score', 'submitted_at')
    list_filter = ('quiz',)
    exclude = ('uid',)


@admin.register(NoticeForStudent)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('notice', 'receiver', 'teacher', 'notice_last_for')
    exclude = ('uid',)
    autocomplete_fields = ('student',)


admin.site.register([Subjects, Shift, ExamSchedule, HomeWorkSubmission])
