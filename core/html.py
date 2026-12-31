"""Clean rich text from the editor, so pasted scripts can never run in a student's browser."""
import nh3
from ckeditor.fields import RichTextField

TAGS = {"p", "br", "strong", "b", "em", "i", "u", "s", "ul", "ol", "li", "h1", "h2", "h3", "a", "img", "table",
        "thead", "tbody", "tr", "td", "th", "blockquote", "hr", "sub", "sup"}


def clean_html(text):
    return nh3.clean(text or "", tags=TAGS)


class SafeRichTextField(RichTextField):
    """RichTextField that is cleaned on every save."""

    def pre_save(self, instance, add):
        value = getattr(instance, self.attname)
        if value:
            value = clean_html(value)
            setattr(instance, self.attname, value)
        return value

    def deconstruct(self):
        # The column is plain text; migrations do not need this class
        name, _, args, kwargs = super().deconstruct()
        return name, "django.db.models.TextField", args, kwargs
