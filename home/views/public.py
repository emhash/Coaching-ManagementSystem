from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from users.models import ClassWithSubject, MakeBatch, Student, StudetFeedback, Subjects, Teacher
from website.models import (
    Achievement,
    Announcement,
    Blog,
    Category,
    Faq,
    GalleryPhoto,
    SampleQuestion,
)

from ..forms import ContactForm


def batches_with_classes(classes):
    """Batches that have a routine, with their classes and free seats."""
    slots = MakeBatch.objects.filter(class_name__in=classes).select_related('batch__shift', 'class_name')
    rows = {}
    for slot in slots:
        row = rows.setdefault(slot.batch, {'batch': slot.batch, 'classes': [], 'start': None, 'end': None})
        if slot.class_name not in row['classes']:
            row['classes'].append(slot.class_name)
        if slot.start_class and slot.end_class:
            row['start'] = min(filter(None, (row['start'], slot.start_class)))
            row['end'] = max(filter(None, (row['end'], slot.end_class)))
    return [{**row, 'free': row['batch'].seats_left()} for row in rows.values()]


def home(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if not form.cleaned_data['website']:
            form.save()
        messages.success(request, "আপনার কথা পেয়েছি। আমরা এই নাম্বারে যোগাযোগ করব।")
        return redirect('/#contact')

    classes = ClassWithSubject.objects.filter(is_open=True).prefetch_related('subjects')
    context = {
        'form': form,
        'classes': classes,
        # Real numbers from the database, never made up
        'info': [
            ('fa-user-graduate', Student.objects.active().count(), 'শিক্ষার্থী'),
            ('fa-laptop-code', classes.count(), 'শ্রেণী'),
            ('fa-chalkboard-teacher', Teacher.objects.filter(t_approval=True).count(), 'শিক্ষক'),
            ('fa-book', Subjects.objects.filter(classwithsubject__in=classes).distinct().count(), 'বিষয়'),
        ],
        'categories': Category.objects.all(),
        'teachers': Teacher.objects.filter(t_approval=True, show_on_website=True),
        'reviews': StudetFeedback.objects.filter(show_on_website=True, may_publish=True)
        .exclude(report='').select_related('student')[:6],
        'blogs': Blog.objects.filter(is_published=True)[:3],
        'announcements': Announcement.objects.showing('public')[:4],
        'batches': batches_with_classes(classes),
        'achievements': Achievement.objects.all()[:8],
        'photos': GalleryPhoto.objects.all()[:8],
        'faqs': Faq.objects.all(),
        'questions': SampleQuestion.objects.all()[:5],
    }
    return render(request, 'main/index.html', context)


def blog_detail(request, pk):
    return render(request, 'home/blog_detail.html', {'blog': get_object_or_404(Blog, pk=pk, is_published=True)})


def blog_list(request):
    blogs = Paginator(Blog.objects.filter(is_published=True), 9).get_page(request.GET.get('page'))
    return render(request, 'home/blog_list.html', {'blogs': blogs, 'page': blogs})
