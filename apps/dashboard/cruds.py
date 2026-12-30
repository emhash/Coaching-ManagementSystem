"""Office screens. Each class is a complete list/search/filter/CSV/create/edit/delete module."""
from django.db.models import Count, Q

from apps.academics.forms import BatchForm, ClassLevelForm, RoutineSlotForm, ShiftForm, SubjectForm
from apps.academics.models import Batch, ClassLevel, RoutineSlot, Shift, Subject
from apps.core.crud import Column, Crud, Filter, ListLink, RowAction
from apps.core.text import bn_clock
from apps.exams.forms import ExamForm, ExamScheduleForm
from apps.exams.models import Exam, ExamSchedule
from apps.finance.forms import ExpenseForm, InvoiceForm, SalaryPaymentForm
from apps.finance.models import Expense, Invoice, SalaryPayment, month_label
from apps.finance.services import create_admission_invoice, first_of_month
from apps.users.forms import GuardianOfficeForm, StudentOfficeForm, TeacherOfficeForm
from apps.users.mixins import ManagerRequiredMixin
from apps.users.models import Guardian, Student, Teacher
from apps.website.forms import EnquiryOfficeForm, PostForm, ServiceForm
from apps.website.models import Enquiry, Post, Service


def options(model):
    return lambda: [(row.pk, str(row)) for row in model.objects.all()]


YES_NO = [("True", "হ্যাঁ"), ("False", "না")]


def approval_badge(person):
    return ("good", "অনুমোদিত") if person.is_approved else ("wait", "অপেক্ষমাণ")


def slot_time(slot):
    if slot.start_time and slot.end_time:
        return f"{bn_clock(slot.start_time)} – {bn_clock(slot.end_time)}"
    return None


class OfficeCrud(Crud):
    access_mixin = ManagerRequiredMixin
    namespace = "dashboard"


# --- People ----------------------------------------------------------------------
class PersonCrud(OfficeCrud):
    """People are created with a login (admission or sign-up), so there is no bare "new" form."""

    can_create = False

    @classmethod
    def delete(cls, instance):
        instance.delete()  # raises ProtectedError while fees or salaries exist
        instance.user.delete()


class StudentCrud(PersonCrud):
    model = Student
    form_class = StudentOfficeForm
    route = "students"
    list_links = [ListLink("নতুন ভর্তি", "dashboard:admit")]
    search_fields = ["name", "student_id", "phone", "guardian_phone", "user__email"]
    filters = [
        Filter("শ্রেণি", "class_level", options(ClassLevel)),
        Filter("ব্যাচ", "batch", options(Batch)),
        Filter("অবস্থা", "status", Student.Status.choices),
        Filter("এক্সট্রা ক্লাস", "needs_extra_care", YES_NO),
    ]
    columns = [
        Column("নাম", "name"),
        Column("আইডি", "student_id"),
        Column("শ্রেণি", "class_level"),
        Column("ব্যাচ", "batch"),
        Column("অভিভাবকের মোবাইল", "guardian_phone"),
        Column("অবস্থা", lambda s: approval_badge(s) if s.status == "active" else ("plain", "ছেড়েছে"), "badge"),
    ]
    row_actions = [
        RowAction("বিস্তারিত", "dashboard:student_overview", "eye"),
        RowAction("নতুন পাসওয়ার্ড", "dashboard:student_password", "key"),
    ]

    @classmethod
    def get_queryset(cls, request):
        return Student.objects.select_related("class_level", "batch__shift", "user")

    @classmethod
    def after_save(cls, request, instance):
        if instance.is_approved:
            create_admission_invoice(instance)


class TeacherCrud(PersonCrud):
    model = Teacher
    form_class = TeacherOfficeForm
    route = "teachers"
    search_fields = ["name", "user__email", "user__phone_number"]
    filters = [Filter("বিভাগ", "background", Teacher.Background.choices)]
    columns = [
        Column("নাম", "name"),
        Column("বিভাগ", "get_background_display"),
        Column("মোবাইল", "user.phone_number"),
        Column("মাসিক সম্মানী", "monthly_salary", "money"),
        Column("ওয়েবসাইটে", "show_on_website", "bool"),
        Column("অবস্থা", approval_badge, "badge"),
    ]
    row_actions = [RowAction("নতুন পাসওয়ার্ড", "dashboard:teacher_password", "key")]
    empty_text = "এখনো কোনো শিক্ষক নেই। শিক্ষকেরা ওয়েবসাইট থেকে অ্যাকাউন্ট খুললে এখানে দেখা যাবে।"

    @classmethod
    def get_queryset(cls, request):
        return Teacher.objects.select_related("user")


class GuardianCrud(PersonCrud):
    model = Guardian
    form_class = GuardianOfficeForm
    route = "guardians"
    search_fields = ["name", "user__email", "user__phone_number", "children__name"]
    columns = [
        Column("নাম", "name"),
        Column("মোবাইল", "user.phone_number"),
        Column("সন্তান", lambda g: ", ".join(str(c) for c in g.children.all())),
        Column("অবস্থা", approval_badge, "badge"),
    ]
    row_actions = [RowAction("নতুন পাসওয়ার্ড", "dashboard:guardian_password", "key")]
    empty_text = "এখনো কোনো অভিভাবক অ্যাকাউন্ট খোলেননি।"

    @classmethod
    def get_queryset(cls, request):
        return Guardian.objects.select_related("user").prefetch_related("children")


class EnquiryCrud(OfficeCrud):
    model = Enquiry
    form_class = EnquiryOfficeForm
    route = "enquiries"
    search_fields = ["name", "phone"]
    filters = [Filter("অবস্থা", "status", Enquiry.Status.choices)]
    columns = [
        Column("নাম", "name"),
        Column("মোবাইল", "phone"),
        Column("শ্রেণি", "class_level"),
        Column("এসেছে", "created_at", "date"),
        Column("ফ্রি ক্লাস শেষ", "trial_end", "date"),
        Column("অবস্থা", "badge", "badge"),
    ]
    row_actions = [RowAction("ভর্তি করুন", "dashboard:admit_enquiry", "user-plus")]
    empty_text = "ওয়েবসাইটের ফর্ম থেকে কেউ যোগাযোগ করলে এখানে দেখা যাবে।"

    @classmethod
    def get_queryset(cls, request):
        return Enquiry.objects.select_related("class_level")


# --- Study setup -----------------------------------------------------------------
class SubjectCrud(OfficeCrud):
    model = Subject
    form_class = SubjectForm
    route = "subjects"
    search_fields = ["name"]
    columns = [Column("বিষয়", "name")]


class ShiftCrud(OfficeCrud):
    model = Shift
    form_class = ShiftForm
    route = "shifts"
    columns = [Column("শিফট", "name")]


class ClassLevelCrud(OfficeCrud):
    model = ClassLevel
    form_class = ClassLevelForm
    route = "classes"
    page_size = 50
    columns = [
        Column("শ্রেণি", "name"),
        Column("বিভাগ", "get_group_display"),
        Column("মাসিক বেতন", "monthly_fee", "money"),
        Column("ভর্তি ফি", "admission_fee", "money"),
        Column("ভর্তি চলছে", "is_active", "bool"),
    ]


class BatchCrud(OfficeCrud):
    model = Batch
    form_class = BatchForm
    route = "batches"
    search_fields = ["name"]
    filters = [Filter("শিফট", "shift", options(Shift))]
    columns = [
        Column("ব্যাচ", "name"),
        Column("শিফট", "shift"),
        Column("আসন", "capacity"),
        Column("ভর্তি আছে", "filled"),
        Column("খালি", lambda b: b.capacity - b.filled),
        Column("এক্সট্রা ক্লাস", "is_extra_care", "bool"),
    ]

    @classmethod
    def get_queryset(cls, request):
        active = Q(students__is_approved=True, students__status=Student.Status.ACTIVE)
        return Batch.objects.select_related("shift").annotate(
            filled=Count("students", filter=active)
        ).order_by("shift", "name")


class RoutineSlotCrud(OfficeCrud):
    model = RoutineSlot
    form_class = RoutineSlotForm
    route = "routine"
    help_text = "শিক্ষক, ব্যাচ বা রুমের সময় মিলে গেলে সংরক্ষণ হবে না।"
    page_size = 50
    search_fields = ["teacher__name", "subject__name", "room"]
    filters = [
        Filter("ব্যাচ", "batch", options(Batch)),
        Filter("শ্রেণি", "class_level", options(ClassLevel)),
        Filter("শিক্ষক", "teacher", options(Teacher)),
    ]
    columns = [
        Column("শ্রেণি", "class_level"),
        Column("ব্যাচ", "batch.name"),
        Column("বিষয়", "subject"),
        Column("শিক্ষক", "teacher"),
        Column("বার", "day_names"),
        Column("সময়", slot_time),
        Column("রুম", "room"),
    ]

    @classmethod
    def get_queryset(cls, request):
        return RoutineSlot.objects.select_related("batch", "class_level", "subject", "teacher")


# --- Exams -----------------------------------------------------------------------
class ExamCrud(OfficeCrud):
    model = Exam
    form_class = ExamForm
    route = "exams"
    search_fields = ["name"]
    filters = [Filter("ধরন", "kind", Exam.Kind.choices)]
    columns = [
        Column("পরীক্ষা", "name"),
        Column("ধরন", "get_kind_display"),
        Column("শ্রেণি", lambda e: e.class_level or "সব শ্রেণি"),
        Column("তারিখ", "date", "date"),
        Column("পূর্ণমান", "out_of"),
        Column("ফল", lambda e: ("good", "প্রকাশিত") if e.is_published else ("wait", "প্রকাশ হয়নি"), "badge"),
    ]

    @classmethod
    def get_queryset(cls, request):
        return Exam.objects.select_related("class_level")


class ExamScheduleCrud(OfficeCrud):
    model = ExamSchedule
    form_class = ExamScheduleForm
    route = "exam-schedules"
    columns = [
        Column("শিরোনাম", "title"),
        Column("ব্যাচ", lambda s: s.batch or "সব ব্যাচ"),
        Column("দেওয়া হয়েছে", "created_at", "date"),
    ]
    row_actions = [RowAction("ডাউনলোড", "exams:schedule_download", "download")]


# --- Money -----------------------------------------------------------------------
class InvoiceCrud(OfficeCrud):
    model = Invoice
    form_class = InvoiceForm
    route = "invoices"
    list_links = [ListLink("মাসের বেতন ধরুন", "finance:generate", "calendar-plus")]
    search_fields = ["student__name", "student__student_id", "student__guardian_phone"]
    filters = [
        Filter("খাত", "kind", Invoice.Kind.choices),
        Filter(
            "মাস", "period",
            lambda: [(d.isoformat(), month_label(d)) for d in
                     Invoice.objects.order_by("-period").values_list("period", flat=True).distinct()],
        ),
        Filter("শ্রেণি", "student__class_level", options(ClassLevel)),
    ]
    columns = [
        Column("শিক্ষার্থী", "student"),
        Column("ফি", str),
        Column("মোট", "payable", "money"),
        Column("দেওয়া", "paid", "money"),
        Column("বাকি", "due", "money"),
        Column("অবস্থা", "status", "badge"),
    ]
    row_actions = [RowAction("টাকা নিন", "finance:collect", "hand-coins")]

    @classmethod
    def get_queryset(cls, request):
        return Invoice.objects.with_totals().select_related("student")

    @classmethod
    def before_save(cls, request, instance):
        instance.period = first_of_month(instance.period)


class ExpenseCrud(OfficeCrud):
    model = Expense
    form_class = ExpenseForm
    route = "expenses"
    search_fields = ["title"]
    filters = [Filter("খাত", "category", Expense.Category.choices)]
    columns = [
        Column("বিবরণ", "title"),
        Column("খাত", "get_category_display"),
        Column("টাকা", "amount", "money"),
        Column("তারিখ", "spent_on", "date"),
    ]


class SalaryPaymentCrud(OfficeCrud):
    model = SalaryPayment
    form_class = SalaryPaymentForm
    route = "salaries"
    search_fields = ["teacher__name"]
    columns = [
        Column("শিক্ষক", "teacher"),
        Column("মাস", lambda s: month_label(s.period)),
        Column("টাকা", "amount", "money"),
        Column("মাধ্যম", "get_method_display"),
        Column("দেওয়া হয়েছে", "paid_on", "date"),
    ]

    @classmethod
    def get_queryset(cls, request):
        return SalaryPayment.objects.select_related("teacher")


# --- Website ---------------------------------------------------------------------
class ServiceCrud(OfficeCrud):
    model = Service
    form_class = ServiceForm
    route = "services"
    columns = [Column("ক্রম", "order"), Column("সুবিধা", "title"), Column("বিবরণ", "description")]


class PostCrud(OfficeCrud):
    model = Post
    form_class = PostForm
    route = "posts"
    search_fields = ["title", "body"]
    columns = [
        Column("শিরোনাম", "title"),
        Column("তারিখ", "published_on", "date"),
        Column("প্রকাশিত", "is_published", "bool"),
    ]


ALL = [
    StudentCrud, TeacherCrud, GuardianCrud, EnquiryCrud, SubjectCrud, ShiftCrud, ClassLevelCrud, BatchCrud,
    RoutineSlotCrud, ExamCrud, ExamScheduleCrud, InvoiceCrud, ExpenseCrud, SalaryPaymentCrud, ServiceCrud, PostCrud,
]
