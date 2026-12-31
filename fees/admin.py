from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from core.templatetags.ui import money

from .models import Expense, Fee, Payment, TeacherPayment
from .services import make_monthly_fees, month_summary


class MonthlyFeeForm(forms.Form):
    month = forms.DateField(label="কোন মাসের বেতন", input_formats=["%Y-%m"],
                            widget=forms.DateInput(attrs={"type": "month", "class": "form-control"}, format="%Y-%m"))
    last_date = forms.DateField(label="পরিশোধের শেষ তারিখ",
                                widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"))


class DueFilter(admin.SimpleListFilter):
    title = "অবস্থা"
    parameter_name = "due"

    def lookups(self, request, model_admin):
        return [("yes", "বাকি আছে"), ("no", "পরিশোধ")]

    def queryset(self, request, queryset):
        return {"yes": queryset.filter(due__gt=0), "no": queryset.filter(due__lte=0)}.get(self.value(), queryset)


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 1


@admin.register(Fee)
class FeeAdmin(admin.ModelAdmin):
    change_list_template = "fees/fee_list.html"
    list_display = ("student", "__str__", "show_payable", "show_paid", "show_due", "last_date")
    list_filter = (DueFilter, "kind", "month", "student__class_subjects", "student__batch")
    list_select_related = ("student",)
    search_fields = ("student__s_name", "student__s_id", "student__guardian_phone")
    autocomplete_fields = ("student",)
    inlines = [PaymentInline]

    def get_queryset(self, request):
        return super().get_queryset(request).with_totals()

    @admin.display(description="মোট", ordering="payable")
    def show_payable(self, fee):
        return money(fee.payable)

    @admin.display(description="দেওয়া", ordering="paid")
    def show_paid(self, fee):
        return money(fee.paid)

    @admin.display(description="বাকি", ordering="due")
    def show_due(self, fee):
        return format_html('<b style="color:{}">{}</b>', "#c0392b" if fee.due > 0 else "#1e8449", money(fee.due))

    def get_urls(self):
        return [
            path("monthly/", self.admin_site.admin_view(self.monthly), name="fees_fee_monthly"), *super().get_urls()
        ]

    def changelist_view(self, request, extra_context=None):
        summary = month_summary(timezone.localdate())
        return super().changelist_view(request, {
            **(extra_context or {}), "summary": summary, "total_due": Fee.objects.total_due(),
        })

    def monthly(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied
        today = timezone.localdate()
        form = MonthlyFeeForm(request.POST or None, initial={"month": today, "last_date": max(today, today.replace(day=10))})
        if form.is_valid():
            made, no_fee = make_monthly_fees(**form.cleaned_data)
            messages.success(request, f"{made} জনের বেতন ধরা হয়েছে। আগে ধরা থাকলে আবার ধরা হয়নি।")
            if no_fee:
                messages.warning(request, f"{no_fee} জনের শ্রেণীতে মাসিক বেতন লেখা নেই, তাই বাদ গেছে।")
            return redirect("admin:fees_fee_changelist")
        return render(request, "fees/monthly.html", {
            **self.admin_site.each_context(request), "form": form, "title": "মাসের বেতন ধরুন", "opts": Fee._meta,
        })


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("receipt_no", "student", "fee", "amount", "method", "paid_on", "print_link")
    list_filter = ("method", "paid_on")
    list_select_related = ("fee__student",)
    search_fields = ("fee__student__s_name", "fee__student__s_id", "transaction_id")
    raw_id_fields = ("fee",)
    date_hierarchy = "paid_on"

    @admin.display(description="শিক্ষার্থী")
    def student(self, payment):
        return payment.fee.student

    @admin.display(description="রসিদ")
    def print_link(self, payment):
        return format_html('<a href="{}">প্রিন্ট</a>', reverse("receipt", args=[payment.pk]))


@admin.register(TeacherPayment)
class TeacherPaymentAdmin(admin.ModelAdmin):
    list_display = ("teacher", "__str__", "amount", "method", "paid_on")
    list_filter = ("teacher", "paid_on")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("title", "amount", "spent_on")
    list_filter = ("spent_on",)
    search_fields = ("title",)
