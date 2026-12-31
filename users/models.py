import random
import uuid
from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.grading import grade
from core.html import SafeRichTextField
from core.schedule import WEEKDAYS, as_day_set, slots_clash
from core.validators import validate_document

from .manager import CustomManager


class CustomUser(AbstractUser):
    username = None
    email = models.EmailField("email_address", unique=True, max_length=354)
    phone_number = models.CharField(max_length=15, blank=True, null=True, db_index=True)

    ROLE_CHOICES = [
        ('student', 'Student'),
        ('teacher', 'Teacher'),
        ('guardian', 'Guardian'),
    ]
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ['phone_number']

    objects = CustomManager()

    class Meta:
        verbose_name_plural = "ইউজার অ্যাকাউন্ট *VIP* "

    @property
    def profile(self):
        """The Student, Teacher or Guardian row of this account, or None."""
        if self.role in dict(self.ROLE_CHOICES):
            try:
                return getattr(self, self.role)
            except ObjectDoesNotExist:
                return None
        return None

    @property
    def is_approved(self):
        return bool(self.profile and self.profile.is_approved)


background_of_teacher = [
        ('science', 'science'),
        ('commerce', 'commerce'),
        ('arts', 'arts'),
]


class ApprovalQuerySet(models.QuerySet):
    """For Student, Teacher and Guardian. ``approval`` is the name of the approval field of the model."""

    approval = ""

    def waiting(self):
        """Finished the registration form and waits for the office. A refused account is switched off."""
        return self.filter(basic_step_of_reg=True, user__is_active=True, **{self.approval: False})


class TeacherQuerySet(ApprovalQuerySet):
    approval = "t_approval"


class GuardianQuerySet(ApprovalQuerySet):
    approval = "g_approval"


class Teacher(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    basic_step_of_reg = models.BooleanField(default=False)
    # BASICS
    t_name = models.CharField(max_length=100)
    profile_pic = models.ImageField(upload_to="teacher", default='teacher.png')
    teacher_background = models.CharField(max_length=20, choices=background_of_teacher)
    qualification = models.CharField("শিক্ষাগত যোগ্যতা", max_length=200, blank=True)
    t_present_adress = models.CharField( max_length=150, null=True, blank=True)
    t_permnt_adress = models.CharField( max_length=150, null=True, blank=True)
    t_extra_phone = models.CharField( max_length=50, null=True, blank=True)

    # admin's permission -->
    t_approval = models.BooleanField(default=False)
    monthly_salary = models.DecimalField("মাসিক সম্মানী", max_digits=10, decimal_places=2, default=0)
    show_on_website = models.BooleanField("ওয়েবসাইটে দেখান", default=False)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TeacherQuerySet.as_manager()

    @property
    def is_approved(self):
        return self.t_approval

    @property
    def name(self):
        return self.t_name

    def __str__(self):
        return self.t_name or self.user.email

    class Meta:
        verbose_name_plural = "ইউজার( শিক্ষক-শিক্ষিকা )"


class_for_student = [
    ('প্রথম', 'প্রথম'),
    ('দ্বিতীয়', 'দ্বিতীয়'),
    ('তৃতীয়', 'তৃতীয়'),
    ('চতুর্থ', 'চতুর্থ'),
    ('পঞ্চম', 'পঞ্চম'),
    ('ষষ্ঠ', 'ষষ্ঠ'),
    ('সপ্তম', 'সপ্তম'),
    ('অস্টম', 'অস্টম'),
    ('নবম(বিজ্ঞান)', 'নবম(বিজ্ঞান)'),
    ('নবম(ব্যাবসায় শিক্ষা)', 'নবম(ব্যাবসায় শিক্ষা)'),
    ('নবম(মানবিক)', 'নবম(মানবিক)'),
    ('দশম(বিজ্ঞান)', 'দশম(বিজ্ঞান)'),
    ('দশম(ব্যাবসায় শিক্ষা)', 'দশম(ব্যাবসায় শিক্ষা)'),
    ('দশম(মানবিক)', 'দশম(মানবিক)'),
    ('একাদশ (বিজ্ঞান)', 'একাদশ (বিজ্ঞান)'),
    ('একাদশ (ব্যাবসায় শিক্ষা)', 'একাদশ (ব্যাবসায় শিক্ষা)'),
    ('একাদশ (মানবিক)', 'একাদশ (মানবিক)'),
    ('দাদশ (বিজ্ঞান)', 'দাদশ (বিজ্ঞান)'),
    ('দাদশ (ব্যাবসায় শিক্ষা)', 'দাদশ (ব্যাবসায় শিক্ষা) '),
    ('দাদশ (মানবিক)', 'দাদশ (মানবিক)'),
    
]

class Subjects(models.Model):
    name = models.CharField(max_length=100 )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "বিষয় যুক্ত করুন"


class ClassWithSubject(models.Model):
    s_class = models.CharField(max_length=50, choices=class_for_student, null=True, blank=True)
    subjects = models.ManyToManyField(Subjects)
    monthly_fee = models.DecimalField("মাসিক বেতন", max_digits=8, decimal_places=2, default=0)
    admission_fee = models.DecimalField("ভর্তি ফি", max_digits=8, decimal_places=2, default=0)
    is_open = models.BooleanField("ভর্তি চলছে", default=True, help_text="টিক না থাকলে ওয়েবসাইট ও ভর্তি ফর্মে দেখাবে না")

    def __str__(self):
        return self.s_class or "নাম নেই"

    class Meta:
        verbose_name_plural = "শ্রেণী হিসেবে বিষয় নির্বাচন"


class Shift(models.Model):
    shift_name = models.CharField( max_length=50)

    def __str__(self):
        return f"{self.shift_name}"

    class Meta:
        verbose_name_plural = "শিফট তৈরি"


class Batch(models.Model):
    shift = models.ForeignKey(Shift, on_delete=models.CASCADE)
    batch_name = models.CharField( max_length=50)
    class_start = models.TimeField( auto_now=False, auto_now_add=False,null=True,blank=True)
    class_end = models.TimeField( auto_now=False, auto_now_add=False,null=True,blank=True)
    max_seat = models.IntegerField(default=35)

    def seats_left(self, without=None):
        """Counted when asked, so it stays right when a student moves to another batch."""
        students = self.student_set.active()
        if without is not None and without.pk:
            students = students.exclude(pk=without.pk)
        return self.max_seat - students.count()

    @property
    def total_available_seats(self):
        return self.seats_left()

    def __str__(self):
        return f"{self.batch_name} ({self.shift})"

    class Meta:
        verbose_name_plural = "ব্যাচ তৈরি"


class MakeBatch(models.Model):
    """One class in the routine: which teacher takes which subject of which class, and when."""

    batch = models.ForeignKey(Batch, on_delete=models.CASCADE)
    class_name = models.ForeignKey( ClassWithSubject, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subjects, on_delete=models.CASCADE, null=True,blank=True)
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True,blank=True)
    days = models.JSONField("বার", default=list, blank=True, help_text="কোনো বার না দিলে প্রতিদিন ধরা হবে")
    start_class = models.TimeField(null=True,blank=True)
    end_class = models.TimeField(null=True, blank=True)

    def __str__(self):
        return f"BATCH : {self.batch} - {self.class_name} - {self.subject} - {self.teacher}"

    class Meta:
        verbose_name_plural = "ব্যাচ ও বিষয় ভিত্তিক শিক্ষক"
        ordering = ["start_class", "pk"]

    # names that core.schedule expects
    @property
    def start_time(self):
        return self.start_class

    @property
    def end_time(self):
        return self.end_class

    @property
    def day_names(self):
        days = as_day_set(self.days)
        return "প্রতিদিন" if len(days) == 7 else ", ".join(name for number, name in WEEKDAYS if number in days)

    def runs_on(self, day):
        return day.weekday() in as_day_set(self.days)

    def clean(self):
        """No two classes at the same time for one teacher or one batch."""
        if self.class_name_id and self.subject_id and not self.class_name.subjects.filter(pk=self.subject_id).exists():
            raise ValidationError({"subject": "এই শ্রেণীর বিষয়ের তালিকায় এটি নেই।"})
        if not (self.start_class and self.end_class):
            return
        if self.start_class >= self.end_class:
            raise ValidationError({"end_class": "শেষ সময় শুরুর পরে হতে হবে।"})
        same = Q(batch=self.batch_id, class_name=self.class_name_id)
        if self.teacher_id:
            same |= Q(teacher=self.teacher_id)
        others = MakeBatch.objects.filter(same, start_class__isnull=False, end_class__isnull=False)
        for other in others.exclude(pk=self.pk):
            if slots_clash(self, other):
                raise ValidationError(
                    f"এই সময়ে আরেকটি ক্লাস আছে: {other.class_name}, {other.subject}, {other.teacher} "
                    f"({other.day_names}, {other.start_class:%H:%M}–{other.end_class:%H:%M})"
                )


class StudentQuerySet(ApprovalQuerySet):
    approval = "s_approval"

    def waiting(self):
        return super().waiting().filter(choose_subjects=True)

    def active(self):
        return self.filter(s_approval=True, is_active=True)

    def of_teacher(self, teacher):
        """Students who take a subject this teacher teaches, in the same class and batch."""
        return self.active().filter(
            batch__makebatch__teacher=teacher,
            batch__makebatch__class_name=models.F("class_subjects"),
            batch__makebatch__subject=models.F("your_subjects"),
        ).distinct()


class Student(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)

    # ADMINS permission -->
    basic_step_of_reg = models.BooleanField(default=False)
    choose_subjects = models.BooleanField(default=False)
    s_approval = models.BooleanField(default=False)
    guardian_phone_is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField("এখনো পড়ছে", default=True, help_text="কোচিং ছেড়ে দিলে টিক তুলে দিন, মুছবেন না")

    # Basic information
    s_name = models.CharField(max_length=170, null=True, blank=True)
    # SET_NULL / PROTECT: deleting a shift, batch or class must never delete its students
    shift = models.ForeignKey(Shift, on_delete=models.SET_NULL, null=True, blank=True)
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True)
    profile_pic = models.ImageField( upload_to="student", default='avatar.png')

    # mandatory
    class_subjects = models.ForeignKey(ClassWithSubject, on_delete=models.PROTECT, null=True, blank=True )
    s_id = models.IntegerField(null=True, blank=True, unique=True)
    guardian_phone = models.CharField(max_length=15)
    your_subjects = models.ManyToManyField(Subjects, blank=True, verbose_name="যেসব বিষয় পড়বে")

    # Optional fields
    s_phone = models.CharField(max_length=15, blank=True, null=True)
    guardian_email = models.EmailField(max_length=100, blank=True, null=True)
    needs_extra_class = models.BooleanField("এক্সট্রা ক্লাস দরকার", default=False)
    discount_percent = models.PositiveSmallIntegerField(
        "বেতন ছাড় (%)", default=0, validators=[MaxValueValidator(100)], help_text="মাসিক বেতনে নিজে থেকেই বাদ যাবে"
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = StudentQuerySet.as_manager()

    @property
    def is_approved(self):
        return self.s_approval

    @property
    def name(self):
        return self.s_name

    def clean(self):
        if self.batch_id and self.is_active and self.batch.seats_left(without=self) < 1:
            raise ValidationError({"batch": "এই ব্যাচে আর আসন খালি নেই।"})
        if self.s_approval and self.is_active and not self.batch_id:
            raise ValidationError({"batch": "অনুমোদনের আগে একটি ব্যাচ দিন।"})

    def save(self, *args, **kwargs):
        if self.s_id is None:
            self.s_id = self.new_id()
        super().save(*args, **kwargs)

    @classmethod
    def new_id(cls):
        while True:
            number = random.randint(100000, 999999)
            if not cls.objects.filter(s_id=number).exists():
                return number

    def routine(self):
        """Only this student's batch, class and chosen subjects."""
        return MakeBatch.objects.filter(
            batch=self.batch, class_name=self.class_subjects, subject__in=self.your_subjects.all()
        ).select_related("batch__shift", "class_name", "subject", "teacher") if self.batch else MakeBatch.objects.none()

    def __str__(self):
        return self.s_name or f"STUDENT ID - {self.s_id}"

    class Meta:
        verbose_name_plural = "ইউজার ( শিক্ষার্থী )"


class Guardian(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    basic_step_of_reg = models.BooleanField(default=False)

    # BASICS
    g_name = models.CharField(max_length=100)
    children = models.ManyToManyField(Student, blank=True)
    present_adress = models.CharField( max_length=150,blank=True, null=True)
    extra_phone_no = models.CharField( max_length=50, blank=True, null=True)

    # admin's permission -->
    g_approval = models.BooleanField(default=False)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = GuardianQuerySet.as_manager()

    @property
    def is_approved(self):
        return self.g_approval

    @property
    def name(self):
        return self.g_name

    def __str__(self):
        return self.g_name or self.user.email

    class Meta:
        verbose_name_plural = "ইউজার ( অভিভাবক )"


class CreateExam(models.Model):
    exam_name = models.CharField(max_length=150)
    out_of = models.PositiveIntegerField(default=100, validators=[MinValueValidator(1)])
    exam_date = models.DateField("তারিখ", null=True, blank=True)
    is_published = models.BooleanField(
        "ফল প্রকাশিত", default=False, help_text="টিক দিলে শিক্ষার্থী ফল দেখবে, আর শিক্ষক নম্বর বদলাতে পারবেন না"
    )

    def __str__(self):
        return self.exam_name

    class Meta:
        verbose_name_plural = "পরীক্ষা তৈরি করুন"
        ordering = ["-pk"]


class MarksOfStudent(models.Model):
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True)
    std = models.ForeignKey(Student, on_delete=models.CASCADE)
    student_id = models.IntegerField(editable=False)
    subject = models.CharField(max_length=150)
    exam_type = models.ForeignKey(CreateExam, on_delete=models.CASCADE)
    mark = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])

    def __str__(self):
        return f"{self.std} - {self.subject}"

    def save(self, *args, **kwargs):
        self.student_id = self.std.s_id
        super().save(*args, **kwargs)

    def clean(self):
        if self.exam_type_id and self.mark is not None and self.mark > self.exam_type.out_of:
            raise ValidationError({"mark": f"পূর্ণমান {self.exam_type.out_of} এর বেশি দেওয়া যাবে না।"})

    @property
    def the_grade(self):
        return grade(self.mark, self.exam_type.out_of)[0]

    @property
    def the_point(self):
        return grade(self.mark, self.exam_type.out_of)[1]

    class Meta:
        verbose_name_plural = "শিক্ষার্থীদের মার্কস"
        constraints = [
            models.UniqueConstraint(fields=["std", "subject", "exam_type"], name="one_mark_per_exam_subject")
        ]


class MessageForTeacher(models.Model):
    headline = models.CharField( max_length=250)
    description = SafeRichTextField(blank=True, null=True)
    message_for = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    upload_at = models.DateTimeField(auto_now_add=True)
    visited = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.headline

    class Meta:
        verbose_name_plural = "শিক্ষকদের বার্তা পাঠান"
        ordering = ["visited", "-upload_at"]


class MessageForStudent(models.Model):
    headline = models.CharField( max_length=250)
    description = SafeRichTextField(blank=True, null=True)
    message_for = models.ForeignKey(Student, on_delete=models.CASCADE)
    upload_at = models.DateTimeField(auto_now_add=True)
    visited = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.headline

    class Meta:
        verbose_name_plural = "শিক্ষার্থীদের বার্তা পাঠান"
        ordering = ["visited", "-upload_at"]


class MaterialQuerySet(models.QuerySet):
    def for_student(self, student):
        """Same class, same batch (or every batch) and a subject the student takes."""
        return self.filter(
            Q(batch=student.batch_id) | Q(batch__isnull=True),
            for_class=student.class_subjects_id, subject__in=student.your_subjects.all(),
        ).select_related("subject", "teacher", "batch__shift", "for_class")


class NoteAndSheet(models.Model):
    title = models.CharField( max_length= 150)
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)
    for_class = models.ForeignKey(ClassWithSubject, on_delete=models.CASCADE)
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subjects, on_delete=models.CASCADE)
    upload_note = models.FileField(upload_to="notes", validators=[validate_document])

    objects = MaterialQuerySet.as_manager()

    def __str__(self):
        return self.title

    class Meta:
        verbose_name_plural = "শিক্ষকদের দেওয়া নোট"
        ordering = ["-pk"]


class HomeWork(models.Model):
    title = models.CharField( max_length= 150)
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)
    hw_detail = SafeRichTextField()
    last_day_of_submit = models.DateField( auto_now=False, auto_now_add=False)
    for_class = models.ForeignKey(ClassWithSubject, on_delete=models.CASCADE)
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subjects, on_delete=models.CASCADE)

    objects = MaterialQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "শিক্ষকদের দেওয়া বাড়িরকাজ"
        ordering = ["-last_day_of_submit"]

    def __str__(self):
        return self.title

    @property
    def is_open(self):
        return timezone.localdate() <= self.last_day_of_submit


class HomeWorkSubmission(models.Model):
    homework = models.ForeignKey(HomeWork, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="submissions")
    answer = models.TextField("উত্তর", blank=True)
    file = models.FileField("খাতার ছবি বা ফাইল", upload_to="homework", blank=True, validators=[validate_document])
    comment = models.CharField("শিক্ষকের মন্তব্য", max_length=250, blank=True)
    is_checked = models.BooleanField("দেখা হয়েছে", default=False)
    submitted_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "জমা দেওয়া বাড়ির কাজ"
        ordering = ["student__s_name"]
        constraints = [models.UniqueConstraint(fields=["homework", "student"], name="one_submission_per_homework")]

    def __str__(self):
        return f"{self.student} - {self.homework}"


# base model , that data are common for others model also.
class CommonBaseModel(models.Model):
    uid = models.UUIDField(primary_key=True, default= uuid.uuid4)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


# inheriting my common base model that are common in this model also
class QuizCategory(CommonBaseModel):
    name = models.CharField( max_length=90)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE,null=True,blank=True)
    class_name = models.ForeignKey(ClassWithSubject, on_delete=models.CASCADE,null=True,blank=True)
    subject = models.ForeignKey(Subjects, on_delete=models.CASCADE,null=True,blank=True)
    duration = models.PositiveIntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(300)])
    start_from = models.DateTimeField( auto_now=False, auto_now_add=False, null=True, blank=True)
    end_at = models.DateTimeField("শেষ সময়", null=True, blank=True)

    def __str__(self) -> str:
        return self.name

    class Meta:
        verbose_name_plural = "কুইজ এর ধরন তৈরি"
        ordering = ["-start_from"]

    @property
    def questions(self):
        return self.category.prefetch_related("question")

    @property
    def total_marks(self):
        return sum(q.mark for q in self.category.all())

    @property
    def state(self):
        """'empty', 'soon', 'open' or 'over'"""
        now = timezone.now()
        if not self.category.exists():
            return "empty"
        if self.start_from and now < self.start_from:
            return "soon"
        if self.end_at and now >= self.end_at:
            return "over"
        return "open"

    @property
    def is_locked(self):
        """Questions cannot change after somebody has sat for the quiz."""
        return self.attempts.exists()


class Question(CommonBaseModel):
    category = models.ForeignKey(QuizCategory,related_name='category', on_delete=models.CASCADE)
    ques_name = models.CharField( max_length=400)
    mark = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    how_many_answer_for_this_ques = models.IntegerField(default=4)

    def __str__(self):
        return self.ques_name

    class Meta:
        verbose_name_plural = "কইজ প্রশ্ন তৈরি"
        ordering = ["created_at"]


class Answer(CommonBaseModel):
    answer = models.CharField( max_length=150)
    qustion = models.ForeignKey(Question, related_name='question', on_delete=models.CASCADE)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.answer

    class Meta:
        verbose_name_plural = "কইজ উত্তর তৈরি"
        ordering = ["created_at"]


class QuizAttempt(CommonBaseModel):
    # The page submits itself when time is up; this covers a slow connection
    GRACE = timedelta(seconds=60)

    quiz = models.ForeignKey(QuizCategory, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="quiz_attempts")
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField("প্রাপ্ত নম্বর", null=True, blank=True)

    class Meta:
        verbose_name_plural = "কুইজের ফলাফল"
        ordering = ["-score"]
        constraints = [models.UniqueConstraint(fields=["quiz", "student"], name="one_attempt_per_quiz")]

    def __str__(self):
        return f"{self.student} - {self.quiz}"

    @property
    def deadline(self):
        limit = self.created_at + timedelta(minutes=self.quiz.duration)
        return min(limit, self.quiz.end_at) if self.quiz.end_at else limit

    @property
    def is_overdue(self):
        return timezone.now() > self.deadline + self.GRACE


class AttemptAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="+")
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "question"], name="one_answer_per_question")]


class ApplyForLeave(CommonBaseModel):
    STATUS_CHOICES = [("pending", "অপেক্ষমাণ"), ("approved", "মঞ্জুর"), ("rejected", "নামঞ্জুর")]

    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    reason_for_apply = models.CharField( max_length=250)
    from_date = models.DateField("শুরু", null=True)
    to_date = models.DateField("শেষ", null=True)
    description = models.TextField()
    attachment = models.FileField( upload_to="tacher_reasons", blank=True, validators=[validate_document])
    status = models.CharField("অবস্থা", max_length=10, choices=STATUS_CHOICES, default="pending")

    def __str__(self) -> str:
        return f"{self.teacher} - {self.reason_for_apply}"

    class Meta:
        verbose_name_plural = "শিক্ষকদের ছুটির আবেদন"
        ordering = ["-created_at"]


class NoticeForStudent(CommonBaseModel):
    notice = models.CharField( max_length=250)
    # one student, or a whole batch
    student = models.ForeignKey(Student, on_delete=models.CASCADE, null=True, blank=True)
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, null=True, blank=True)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    notice_last_for = models.DateField(auto_now=False, auto_now_add=False)

    @property
    def receiver(self):
        return self.student or self.batch

    def __str__(self) -> str:
        return f"To {self.receiver} : {self.notice}"

    class Meta:
        verbose_name_plural = "শিক্ষকদের দেওয়া নোটিশ"
        ordering = ["-created_at"]


class StudetFeedback(models.Model):
    already_rated = models.BooleanField(default=False)
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    rate_us = models.IntegerField( null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    report = models.TextField(null=True, blank=True)
    may_publish = models.BooleanField("ওয়েবসাইটে দেখানোর অনুমতি দিয়েছে", default=False)
    show_on_website = models.BooleanField("ওয়েবসাইটে দেখান", default=False)

    def __str__(self):
        return f"{self.student} rates {self.rate_us}"

    class Meta:
        verbose_name_plural = "শিক্ষার্থীদের ফিডব্যাক"


class ExamSchedule(models.Model):
    name = models.CharField( max_length=150)
    file = models.FileField( upload_to="xm_schedule", validators=[validate_document])
    batch = models.ForeignKey(
        Batch, on_delete=models.CASCADE, null=True, blank=True, help_text="খালি রাখলে সব ব্যাচ দেখবে"
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "পরীক্ষার রুটিন"
        ordering = ["-pk"]
