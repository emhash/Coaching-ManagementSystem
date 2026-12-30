from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import DetailView, ListView, TemplateView

from apps.academics.models import ClassLevel
from apps.communication.models import Feedback, Notice
from apps.quizzes.models import Quiz
from apps.users.models import Teacher

from .forms import EnquiryForm
from .models import Post, Service, SiteSettings


class HomeView(TemplateView):
    template_name = "website/home.html"

    def get_context_data(self, **kwargs):
        kwargs.setdefault("form", EnquiryForm())
        return super().get_context_data(
            trial_range=range(1, SiteSettings.load().trial_days + 1),
            services=Service.objects.all(),
            sample_quiz=Quiz.objects.filter(is_sample=True).prefetch_related("questions__choices").first(),
            class_levels=ClassLevel.objects.filter(is_active=True).prefetch_related("subjects"),
            teachers=Teacher.objects.filter(is_approved=True, show_on_website=True),
            notices=Notice.objects.current().filter(show_on_website=True, audience=Notice.Audience.ALL)[:3],
            posts=Post.objects.filter(is_published=True)[:3],
            reviews=Feedback.objects.filter(is_published=True, may_publish=True)
            .exclude(comment="").select_related("student__class_level")[:3],
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        form = EnquiryForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form), status=422)
        if not form.is_spam:
            form.save()
        messages.success(request, "আপনার তথ্য পেয়েছি। অফিস থেকে এই নম্বরে ফোন করা হবে।")
        return redirect(reverse("website:home") + "#admission")


class PostListView(ListView):
    template_name = "website/posts.html"
    context_object_name = "posts"
    paginate_by = 9
    queryset = Post.objects.filter(is_published=True)


class PostDetailView(DetailView):
    template_name = "website/post.html"
    queryset = Post.objects.filter(is_published=True)
