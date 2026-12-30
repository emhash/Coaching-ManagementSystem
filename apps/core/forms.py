from django import forms

from .storage import PrivateStorage
from .text import normalize_bd_phone, to_en_digits


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class TimeInput(forms.TimeInput):
    input_type = "time"

    def __init__(self, **kwargs):
        super().__init__(format="%H:%M", **kwargs)


class DateTimeInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%dT%H:%M", **kwargs)


class StyledFormMixin:
    """Native date/time pickers and one CSS class for every widget."""

    picker_widgets = {
        forms.DateField: DateInput,
        forms.TimeField: TimeInput,
        forms.DateTimeField: DateTimeInput,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            self._show_private_file(name, field)
            picker = self.picker_widgets.get(type(field))
            if picker and not field.widget.is_hidden:
                field.widget = picker(attrs=field.widget.attrs)
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = 5
            if not isinstance(
                field.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)
            ):
                field.widget.attrs.setdefault("class", "input")

    def _show_private_file(self, name, field):
        """A private file has no link to show, so name the current one under the box instead."""
        current = self.initial.get(name)
        if isinstance(field, forms.FileField) and current and isinstance(getattr(current, "storage", None), PrivateStorage):
            field.widget = forms.FileInput(attrs=field.widget.attrs)
            field.help_text = f"এখন আছে: {current.name.rsplit('/', 1)[-1]}। বদলাতে চাইলে নতুন ফাইল দিন।"


class BDPhoneField(forms.CharField):
    """Accepts +880, spaces, dashes and Bangla digits; stores 01XXXXXXXXX."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 20)
        super().__init__(**kwargs)
        self.widget.attrs.update({"inputmode": "tel", "autocomplete": "tel", "placeholder": "01XXXXXXXXX"})

    def clean(self, value):
        value = super().clean(value)
        if not value:
            return ""
        phone = normalize_bd_phone(value)
        if phone is None:
            raise forms.ValidationError("১১ সংখ্যার সঠিক মোবাইল নম্বর দিন, যেমন 01712345678।")
        return phone


class BnDecimalField(forms.DecimalField):
    """Decimal input that also understands Bangla digits."""

    def to_python(self, value):
        return super().to_python(to_en_digits(value) if isinstance(value, str) else value)
