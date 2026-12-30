from apps.core.admin_tools import register_all

from .models import Expense, Invoice, Payment, SalaryPayment

register_all(Expense, Invoice, Payment, SalaryPayment)
