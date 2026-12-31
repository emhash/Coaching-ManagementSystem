from datetime import date

from django.core.exceptions import ValidationError
from django.urls import reverse

from fees.models import Fee, Payment
from fees.services import make_monthly_fees, month_summary, next_month
from users.models import Student

from .base import SchoolCase


class FeeTests(SchoolCase):
    def setUp(self):
        Student.objects.filter(pk=self.classmate.pk).update(is_active=False)
        Student.objects.filter(pk=self.student.pk).update(discount_percent=25)
        self.month = date(2099, 1, 15)
        self.made = make_monthly_fees(self.month, date(2099, 1, 10))

    def test_once_per_month_with_discount(self):
        self.assertEqual(self.made, (1, 0))
        self.assertEqual(make_monthly_fees(self.month, date(2099, 1, 10)), (0, 0))
        fee = Fee.objects.with_totals().get()
        self.assertEqual((fee.month, fee.payable, fee.due), (date(2099, 1, 1), 750, 750))

    def test_payment_cannot_exceed_due(self):
        fee = Fee.objects.get()
        payment = Payment.objects.create(fee=fee, amount=500, paid_on=date(2099, 1, 5))
        with self.assertRaises(ValidationError):
            Payment(fee=fee, amount=300).clean()
        Payment(fee=fee, amount=250).clean()
        payment.clean()  # editing an old payment does not count it twice
        self.assertEqual(month_summary(self.month)["income"], 500)
        self.assertEqual(self.student.fees.total_due(), 250)

    def test_receipt_is_private(self):
        payment = Payment.objects.create(fee=Fee.objects.get(), amount=100)
        url = reverse("receipt", args=[payment.pk])
        self.assertEqual(
            [self.status(w, url) for w in (self.student, self.guardian, self.admin, self.teacher)], [200, 200, 200, 404]
        )

    def test_next_month(self):
        self.assertEqual(next_month(date(2026, 12, 31)), date(2027, 1, 1))


class AdminTests(SchoolCase):
    def test_approve_action(self):
        waiting = self.make_student(self.math, s_approval=False)
        no_batch = self.make_student(self.math, s_approval=False)
        Student.objects.filter(pk=no_batch.pk).update(batch=None)
        self.client.force_login(self.admin)
        self.client.post(reverse("admin:users_student_changelist"), {
            "action": "approve", "_selected_action": [waiting.pk, no_batch.pk],
        })
        waiting.refresh_from_db()
        no_batch.refresh_from_db()
        self.assertEqual((waiting.s_approval, no_batch.s_approval), (True, False))
        self.assertEqual(waiting.fees.get().amount, 300)

    def test_monthly_button(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("admin:fees_fee_monthly"), {"month": "2099-02", "last_date": "2099-02-10"})
        self.assertEqual(Fee.objects.filter(month=date(2099, 2, 1)).count(), 2)
