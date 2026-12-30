from django.urls import path

from . import views

app_name = "finance"

urlpatterns = [
    path("finance/", views.FinanceSummaryView.as_view(), name="summary"),
    path("finance/generate/", views.GenerateInvoicesView.as_view(), name="generate"),
    path("finance/invoices/<int:pk>/collect/", views.CollectPaymentView.as_view(), name="collect"),
    path("finance/receipts/<int:pk>/", views.ReceiptView.as_view(), name="receipt"),
    path("my-salary/", views.MySalaryView.as_view(), name="my_salary"),
    path("student/<int:pk>/fees/", views.StudentFeesView.as_view(), name="student_fees"),
]
