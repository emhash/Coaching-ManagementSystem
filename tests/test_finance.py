from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.finance.models import Invoice, Payment
from apps.finance.services import generate_monthly_invoices, month_summary, shift_month, total_due

from . import factories as f

JAN = date(2027, 1, 15)


class FinanceTests(TestCase):
    def setUp(self):
        self.s = f.School()
        self.student = f.student(self.s.level, self.s.batch, joined_on=date(2026, 12, 1), discount_percent=25)
        self.manager = f.manager()
        self.client.force_login(self.manager)

    def generate(self):
        return generate_monthly_invoices(JAN, date(2027, 1, 10))

    def pay(self, amount, **extra):
        invoice = Invoice.objects.get()
        return self.client.post(
            reverse("finance:collect", args=[invoice.pk]),
            {"amount": amount, "method": "cash", "paid_on": "2027-01-05", **extra},
        )

    def test_generation_is_repeatable_and_applies_discount(self):
        f.student(self.s.level, self.s.other_batch, status="left", joined_on=date(2026, 12, 1))
        f.student(self.s.level, self.s.other_batch, joined_on=date(2027, 2, 1))
        self.assertEqual(self.generate(), (1, 0))
        self.assertEqual(self.generate(), (0, 0))
        invoice = Invoice.objects.with_totals().get()
        self.assertEqual((invoice.period, invoice.payable, invoice.due), (date(2027, 1, 1), 750, 750))

    def test_part_payment_then_overpayment(self):
        self.generate()
        self.pay("500")
        self.assertEqual(total_due(), Decimal(250))
        self.pay("300")
        self.assertEqual(Payment.objects.count(), 1)
        self.pay("250")
        self.assertEqual(total_due(), 0)
        self.assertEqual(month_summary(JAN)["income"], 750)

    def test_mobile_banking_needs_reference(self):
        self.generate()
        self.pay("100", method="bkash")
        self.assertFalse(Payment.objects.exists())

    def test_receipt_is_private(self):
        self.generate()
        self.pay("100")
        url = reverse("finance:receipt", args=[Payment.objects.get().pk])
        self.client.force_login(self.student.user)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(f.student(self.s.level, self.s.other_batch).user)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_duplicate_month_by_hand_and_protected_delete(self):
        self.generate()
        data = {"student": self.student.pk, "kind": "monthly", "period": "2027-01", "amount": 100, "discount": 0,
                "due_date": "2027-01-10"}
        self.assertEqual(self.client.post(reverse("dashboard:invoice_create"), data).status_code, 200)
        self.assertEqual(Invoice.objects.count(), 1)
        self.client.post(reverse("dashboard:student_delete", args=[self.student.pk]))
        self.student.refresh_from_db()

    def test_month_arithmetic(self):
        self.assertEqual(shift_month(date(2027, 1, 31), -1), date(2026, 12, 1))
        self.assertEqual(shift_month(date(2026, 12, 31), 1), date(2027, 1, 1))
