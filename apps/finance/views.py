from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.generic import FormView, TemplateView

from apps.users.mixins import ApprovedUserMixin, ManagerRequiredMixin, StudentScopedMixin, TeacherRequiredMixin
from apps.users.policies import can_see_fees, require, visible_students

from .forms import GenerateInvoicesForm, PaymentForm
from .models import Invoice, Payment
from .services import (
    OverpaymentError,
    first_of_month,
    generate_monthly_invoices,
    month_summary,
    record_payment,
    shift_month,
    total_due,
)


class StudentFeesView(StudentScopedMixin, TemplateView):
    template_name = "finance/student_fees.html"
    active_tab = "fees"
    fees_page = True

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            invoices=self.student.invoices.with_totals().prefetch_related("payments"),
            due=total_due([self.student]), **kwargs,
        )


class GenerateInvoicesView(ManagerRequiredMixin, FormView):
    template_name = "finance/generate.html"
    form_class = GenerateInvoicesForm

    def get_initial(self):
        today = timezone.localdate()
        return {"month": first_of_month(today), "due_date": max(today, today.replace(day=10))}

    def form_valid(self, form):
        created, no_fee = generate_monthly_invoices(form.cleaned_data["month"], form.cleaned_data["due_date"])
        messages.success(self.request, f"{created} জনের বেতন ধরা হয়েছে। আগে ধরা থাকলে আবার ধরা হয়নি।")
        if no_fee:
            messages.warning(self.request, f"{no_fee} জনের শ্রেণিতে মাসিক বেতন লেখা নেই, তাই বাদ গেছে।")
        return redirect("dashboard:invoice_list")


class CollectPaymentView(ManagerRequiredMixin, FormView):
    template_name = "finance/collect.html"
    form_class = PaymentForm

    def dispatch(self, request, *args, **kwargs):
        self.invoice = get_object_or_404(Invoice.objects.with_totals().select_related("student"), pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {"amount": self.invoice.due, "paid_on": timezone.localdate()}

    def form_valid(self, form):
        try:
            payment = record_payment(self.invoice, self.request.user, **form.cleaned_data)
        except OverpaymentError:
            form.add_error("amount", "বাকি টাকার চেয়ে বেশি নেওয়া যাবে না।")
            return self.form_invalid(form)
        messages.success(self.request, "টাকা জমা হয়েছে।")
        return redirect("finance:receipt", payment.pk)

    def get_context_data(self, **kwargs):
        return super().get_context_data(invoice=self.invoice, **kwargs)


class ReceiptView(ApprovedUserMixin, TemplateView):
    template_name = "finance/receipt.html"

    def get_context_data(self, **kwargs):
        payment = get_object_or_404(
            Payment.objects.select_related("invoice__student", "received_by"), pk=self.kwargs["pk"]
        )
        user = self.request.user
        require(can_see_fees(user) and visible_students(user).filter(pk=payment.invoice.student_id).exists())
        return super().get_context_data(payment=payment, balance=payment.invoice.balance(), **kwargs)


class FinanceSummaryView(ManagerRequiredMixin, TemplateView):
    template_name = "finance/summary.html"

    def get_context_data(self, **kwargs):
        today = timezone.localdate()
        months = [month_summary(shift_month(today, -i)) for i in range(6)]
        debtors = (
            Invoice.objects.unpaid().order_by()
            .values("student", "student__name", "student__student_id", "student__guardian_phone")
            .annotate(total=Sum("due")).order_by("-total")
        )
        return super().get_context_data(
            months=months, this_month=months[0], due=total_due(), debtors=debtors[:50], **kwargs
        )


class MySalaryView(TeacherRequiredMixin, TemplateView):
    template_name = "finance/my_salary.html"

    def get_context_data(self, **kwargs):
        payments = self.teacher.salary_payments.all()
        return super().get_context_data(
            payments=payments, total=payments.aggregate(total=Sum("amount"))["total"] or 0, **kwargs
        )
