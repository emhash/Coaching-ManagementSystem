"""Building blocks of the panels. Available in every template without {% load %}.

    {% box "শিরোনাম" icon="bx-receipt" search=True %} ... {% endbox %}    a white box with a heading
    {% stat "মোট বাকি" "৳৫০০" "bx-wallet" tone="bad" url=link %}          a figure
    {% dash_card url "small" "Big" "book.png" %}                         the picture card
    {% empty "এখনো কিছু নেই।" "bx-inbox" %}                               what a list shows when it is empty
    {% form_fields form %}                                               every field of a form
"""
from django import template
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse

from home.navigation import mark_active, menu_for

register = template.Library()


@register.simple_tag(takes_context=True)
def page_url(context, page):
    """A student page: the student's own, or the child's when a guardian is looking."""
    child = context.get("child")
    return reverse("guardian_child", args=[child.pk, page]) if child else reverse("student_dashb", args=[page])


@register.inclusion_tag("panel/menu.html", takes_context=True)
def panel_menu(context):
    request = context["request"]
    groups = menu_for(request.user, context.get("child"))
    mark_active(groups, request.path)
    return {"groups": groups, "badges": context.get("badges", {})}


@register.simple_block_tag
def box(content, title="", icon="bx-receipt", search=False, link="", link_text="", css="", id=""):
    return render_to_string("components/box.html", {
        "content": content, "title": title, "icon": icon, "search": search, "link": link, "link_text": link_text,
        "css": css, "id": id,
    })


@register.inclusion_tag("components/card.html")
def dash_card(url, small, big, image, count=0):
    return {"url": url, "small": small, "big": big, "image": static(f"image/{image}"), "count": count}


@register.inclusion_tag("components/stat.html")
def stat(label, value, icon="bx-bar-chart", tone="", url="", note=""):
    return {"label": label, "value": value, "icon": icon, "tone": tone, "url": url, "note": note}


@register.inclusion_tag("components/empty.html")
def empty(text, icon="bx-inbox"):
    return {"text": text, "icon": icon}


@register.inclusion_tag("components/form_fields.html")
def form_fields(form, columns=2):
    return {"form": form, "columns": columns}


@register.filter
def value_of(mapping, key):
    """{{ badges|value_of:row.badge }}"""
    try:
        return mapping.get(key, "")
    except AttributeError:
        return ""
