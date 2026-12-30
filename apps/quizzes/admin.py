from apps.core.admin_tools import register_all

from .models import Choice, Question, Quiz, QuizAttempt

register_all(Choice, Question, Quiz, QuizAttempt)
