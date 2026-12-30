from django import forms

from apps.core.forms import StyledFormMixin
from apps.users.models import Student

from .models import Expense, Invoice, Payment, SalaryPayment
from .services import first_of_month


class MonthField(forms.DateField):
    """<input type="month">; gives the first day of the month."""

    widget = forms.DateInput(format="%Y-%m", attrs={"type": "month"})

    def __init__(self, **kwargs):
        super().__init__(input_formats=["%Y-%m", "%Y-%m-%d"], **kwargs)


class InvoiceForm(StyledFormMixin, forms.ModelForm):
    period = MonthField(label="মাস")

    class Meta:
        model = Invoice
        fields = ["student", "kind", "period", "amount", "discount", "due_date", "note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        students = Student.objects.active()
        if self.instance.pk:
            students = students | Student.objects.filter(pk=self.instance.student_id)
        self.fields["student"].queryset = students

    def clean(self):
        data = super().clean()
        if self.instance.pk and data.get("amount") is not None and data.get("discount") is not None:
            paid = self.instance.amount - self.instance.discount - self.instance.balance()
            if data["amount"] - data["discount"] < paid:
                raise forms.ValidationError(f"এই ফি বাবদ {paid} টাকা আদায় হয়ে গেছে, এর চেয়ে কমানো যাবে না।")
        return data


class GenerateInvoicesForm(StyledFormMixin, forms.Form):
    month = MonthField(label="কোন মাসের বেতন")
    due_date = forms.DateField(label="পরিশোধের শেষ তারিখ")


class PaymentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "method", "reference", "paid_on"]

    def clean(self):
        data = super().clean()
        if data.get("method") not in (None, "cash") and not data.get("reference"):
            self.add_error("reference", "ট্রানজেকশন আইডি লিখুন।")
        return data


class ExpenseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["title", "category", "amount", "spent_on"]


class SalaryPaymentForm(StyledFormMixin, forms.ModelForm):
    period = MonthField(label="যে মাসের সম্মানী")

    class Meta:
        model = SalaryPayment
        fields = ["teacher", "period", "amount", "method", "paid_on", "note"]

    def clean_period(self):
        return first_of_month(self.cleaned_data["period"])
