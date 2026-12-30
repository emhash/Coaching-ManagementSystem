from django import forms

from apps.academics.forms import TeachingScopeForm
from apps.core.forms import StyledFormMixin

from .models import BANGLA_LETTERS, Quiz


class QuizForm(TeachingScopeForm):
    class Meta:
        model = Quiz
        fields = [
            "title", "class_level", "batch", "subject", "duration_minutes", "starts_at", "ends_at", "negative_mark",
        ]


class QuestionForm(StyledFormMixin, forms.Form):
    OPTIONS = 4

    text = forms.CharField(label="প্রশ্ন", max_length=400, widget=forms.Textarea)
    marks = forms.IntegerField(label="নম্বর", min_value=1, max_value=100, initial=1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for i in range(self.OPTIONS):
            self.fields[f"option_{i}"] = forms.CharField(
                label=f"{BANGLA_LETTERS[i]}.", max_length=200, required=i < 2,
                widget=forms.TextInput(attrs={"class": "input"}),
            )
        self.fields["correct"] = forms.TypedChoiceField(
            label="সঠিক উত্তর", coerce=int, choices=[(i, BANGLA_LETTERS[i]) for i in range(self.OPTIONS)],
            widget=forms.RadioSelect, error_messages={"required": "কোনটি সঠিক তা বেছে দিন।"},
        )

    def clean(self):
        data = super().clean()
        options = [data.get(f"option_{i}", "") for i in range(self.OPTIONS)]
        filled = [o for o in options if o]
        if options[: len(filled)] != filled:
            raise forms.ValidationError("মাঝের ঘর খালি রাখবেন না; উত্তরগুলো পরপর লিখুন।")
        if len(set(filled)) != len(filled):
            raise forms.ValidationError("দুটি উত্তর একই হয়ে গেছে।")
        if data.get("correct") is not None and data["correct"] >= len(filled):
            self.add_error("correct", "সঠিক উত্তরের ঘরটি খালি।")
        data["options"] = filled
        return data
