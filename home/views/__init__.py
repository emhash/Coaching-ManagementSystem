from .account import (  # noqa: F401
    authentication,
    change_password,
    edit_profile,
    logout_view,
    page_403,
    register_role,
    registration,
    seen_message,
    userlogin,
)
from .files import downloadfile, media, receipt  # noqa: F401
from .guardian import guardian_child, guardian_dashb  # noqa: F401
from .public import blog_detail, home  # noqa: F401
from .student import quiz_result, student_dashb, take_quiz, view_hw  # noqa: F401
from .teacher import (  # noqa: F401
    add_mark1,
    add_mark2,
    add_mark3,
    add_mark4,
    check_hw,
    delete_hw,
    delete_note,
    delete_notice,
    delete_question,
    question_and_answer_make_by_teacher,
    teacher_dashb,
)
