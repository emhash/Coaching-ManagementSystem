"""Building blocks of the panels. Available in every template without {% load %}."""
from django import template
from django.templatetags.static import static
from django.urls import reverse

register = template.Library()


@register.simple_tag(takes_context=True)
def page_url(context, page):
    """A student page: the student's own, or the child's when a guardian is looking."""
    child = context.get("child")
    return reverse("guardian_child", args=[child.pk, page]) if child else reverse("student_dashb", args=[page])


@register.inclusion_tag("components/card.html")
def dash_card(url, small, big, image):
    """The picture card used on every dashboard."""
    return {"url": url, "small": small, "big": big, "image": static(f"image/{image}")}


@register.inclusion_tag("components/form_fields.html")
def form_fields(form):
    return {"form": form}
