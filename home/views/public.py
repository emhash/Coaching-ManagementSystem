from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from users.models import ClassWithSubject, Student, StudetFeedback, Subjects, Teacher
from website.models import Blog, Category

from ..forms import ContactForm


def home(request):
    if request.user.is_authenticated:
        return redirect('authentication')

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
        'blogs': Blog.objects.filter(is_published=True)[:6],
    }
    return render(request, 'main/index.html', context)


def blog_detail(request, pk):
    return render(request, 'home/blog_detail.html', {'blog': get_object_or_404(Blog, pk=pk, is_published=True)})
