"""Sidebar menus. Add a page by adding one line."""
from dataclasses import dataclass

from django.urls import reverse


@dataclass(frozen=True)
class Item:
    label: str
    url_name: str
    icon: str
    needs_student: bool = False  # URL takes the logged-in student's pk
    badge: str = ""  # key in the counts from context_processors.panel


STUDENT = [
    ("", [
        Item("আজকের দিন", "dashboard:home", "home"),
        Item("রুটিন", "academics:student_routine", "calendar", True),
        Item("শিট ও নোট", "academics:student_notes", "file-text", True),
        Item("বাড়ির কাজ", "academics:student_homework", "notebook-pen", True),
        Item("কুইজ", "quizzes:student_list", "circle-check", True),
    ]),
    ("আমার হিসাব", [
        Item("ফলাফল", "exams:student_results", "trophy", True),
        Item("হাজিরা", "attendance:student", "user-check", True),
        Item("বেতন", "finance:student_fees", "wallet", True),
        Item("আইডি কার্ড", "dashboard:id_card", "id-card", True),
    ]),
    ("যোগাযোগ", [
        Item("নোটিশ", "communication:notices", "megaphone"),
        Item("বার্তা", "communication:inbox", "mail", badge="unread"),
        Item("মতামত দাও", "communication:feedback", "star"),
    ]),
]

GUARDIAN = [
    ("", [
        Item("সন্তানদের খবর", "dashboard:home", "home"),
        Item("নোটিশ", "communication:notices", "megaphone"),
        Item("বার্তা", "communication:inbox", "mail", badge="unread"),
    ]),
]

TEACHER = [
    ("", [
        Item("আজকের দিন", "dashboard:home", "home"),
        Item("আমার রুটিন", "academics:teacher_routine", "calendar"),
        Item("আমার শিক্ষার্থী", "academics:teacher_students", "users"),
    ]),
    ("ক্লাসের কাজ", [
        Item("হাজিরা", "attendance:register", "user-check"),
        Item("নম্বর দিন", "exams:mark_sheet", "pencil"),
        Item("শিট ও নোট", "academics:studynote_list", "file-text"),
        Item("বাড়ির কাজ", "academics:homework_list", "notebook-pen"),
        Item("কুইজ", "quizzes:quiz_list", "circle-check"),
    ]),
    ("যোগাযোগ", [
        Item("নোটিশ দিন", "communication:notice_list", "megaphone"),
        Item("বার্তা", "communication:inbox", "mail", badge="unread"),
        Item("ছুটির আবেদন", "communication:leave_list", "calendar-off"),
        Item("সম্মানী", "finance:my_salary", "wallet"),
    ]),
]

MANAGER = [
    ("", [
        Item("সারসংক্ষেপ", "dashboard:home", "home"),
        Item("অনুমোদন", "dashboard:approvals", "badge-check", badge="pending"),
        Item("ভর্তির আগ্রহ", "dashboard:enquiry_list", "phone", badge="enquiries"),
    ]),
    ("মানুষ", [
        Item("শিক্ষার্থী", "dashboard:student_list", "graduation-cap"),
        Item("শিক্ষক", "dashboard:teacher_list", "users"),
        Item("অভিভাবক", "dashboard:guardian_list", "heart-handshake"),
    ]),
    ("পড়াশোনা", [
        Item("হাজিরা", "attendance:register", "user-check"),
        Item("ক্লাস রুটিন", "dashboard:routineslot_list", "calendar"),
        Item("পরীক্ষা", "dashboard:exam_list", "clipboard-list"),
        Item("নম্বর দিন", "exams:mark_sheet", "pencil"),
        Item("মেধাতালিকা", "exams:merit_list", "trophy"),
        Item("পরীক্ষার রুটিন", "dashboard:examschedule_list", "file-text"),
    ]),
    ("টাকা-পয়সা", [
        Item("আয়-ব্যয়", "finance:summary", "chart-column"),
        Item("বেতন ও ফি", "dashboard:invoice_list", "wallet"),
        Item("শিক্ষকদের সম্মানী", "dashboard:salarypayment_list", "hand-coins"),
        Item("খরচ", "dashboard:expense_list", "receipt"),
    ]),
    ("যোগাযোগ", [
        Item("নোটিশ", "communication:notice_list", "megaphone"),
        Item("বার্তা", "communication:inbox", "mail", badge="unread"),
        Item("ছুটির আবেদন", "dashboard:leaves", "calendar-off", badge="leaves"),
    ]),
    ("সেটআপ", [
        Item("শ্রেণি", "dashboard:classlevel_list", "layers"),
        Item("বিষয়", "dashboard:subject_list", "book-open"),
        Item("ব্যাচ", "dashboard:batch_list", "layout-grid"),
        Item("শিফট", "dashboard:shift_list", "clock"),
    ]),
    ("ওয়েবসাইট", [
        Item("মূল তথ্য", "dashboard:site_settings", "settings"),
        Item("সুবিধা", "dashboard:service_list", "list-checks"),
        Item("খবর ও আয়োজন", "dashboard:post_list", "newspaper"),
        Item("মতামত", "dashboard:feedback", "star"),
    ]),
]


def menu_for(user):
    if user.is_manager:
        return MANAGER
    return {"student": STUDENT, "teacher": TEACHER, "guardian": GUARDIAN}.get(user.role, [])


def build_menu(user, path, counts):
    """Menu with URLs; the longest matching URL is the active one."""
    groups, best = [], None
    for title, items in menu_for(user):
        rows = []
        for item in items:
            url = reverse(item.url_name, args=[user.student.pk] if item.needs_student else [])
            row = {"label": item.label, "url": url, "icon": item.icon, "count": counts.get(item.badge), "active": False}
            rows.append(row)
            if path.startswith(url) and (url != reverse("dashboard:home") or path == url):
                if best is None or len(url) > len(best["url"]):
                    best = row
        groups.append({"title": title, "items": rows})
    if best:
        best["active"] = True
    return groups
