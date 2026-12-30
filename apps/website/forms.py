import re

from django import forms
from django.utils.text import slugify

from apps.academics.models import ClassLevel
from apps.core.forms import BDPhoneField, StyledFormMixin

from .models import Enquiry, Post, Service, SiteSettings


class EnquiryForm(StyledFormMixin, forms.ModelForm):
    """Public form. ``website`` is a honeypot: people never see it, bots fill it."""

    phone = BDPhoneField(label="মোবাইল নম্বর")
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    class Meta:
        model = Enquiry
        fields = ["name", "phone", "class_level", "message"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["class_level"].queryset = ClassLevel.objects.filter(is_active=True)
        self.fields["class_level"].empty_label = "শ্রেণি বেছে নিন"
        self.fields["message"].widget.attrs["rows"] = 3

    @property
    def is_spam(self):
        return bool(self.cleaned_data.get("website"))


class EnquiryOfficeForm(StyledFormMixin, forms.ModelForm):
    phone = BDPhoneField(label="মোবাইল নম্বর")

    class Meta:
        model = Enquiry
        fields = ["name", "phone", "class_level", "status", "trial_start", "message", "note"]

    def clean(self):
        data = super().clean()
        if data.get("status") == Enquiry.Status.TRIAL and not data.get("trial_start"):
            self.add_error("trial_start", "ফ্রি ক্লাস কবে শুরু তা দিন।")
        return data


class PostForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Post
        fields = ["title", "summary", "body", "cover", "published_on", "is_published"]

    def save(self, commit=True):
        if not self.instance.slug:
            self.instance.slug = unique_slug(self.instance.title)
        return super().save(commit)


def unique_slug(title):
    # slugify drops Bangla vowel signs, so join the words by hand when the title is Bangla
    base = slugify(title) if title.isascii() else re.sub(r"[^\w\u0980-\u09FF]+", "-", title).strip("-")
    base, slug, number = base[:140] or "post", base[:140] or "post", 2
    while Post.objects.filter(slug=slug).exists():
        slug, number = f"{base}-{number}", number + 1
    return slug


class ServiceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Service
        fields = ["title", "description", "order"]


class HttpsURLField(forms.URLField):
    """A link typed without a scheme is taken as https."""

    def __init__(self, **kwargs):
        super().__init__(assume_scheme="https", **kwargs)


class SiteSettingsForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = "__all__"
        field_classes = {"facebook_url": HttpsURLField, "map_url": HttpsURLField}
