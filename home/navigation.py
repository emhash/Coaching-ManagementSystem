"""The side menu of every panel. Add a page to a menu by adding one line here.

Each line is (label, page, icon[, badge]). ``badge`` is a key of context_processors.badges.
Office lines end with the permission that is needed to see them.
"""
from django.urls import reverse

STUDENT = [
    ("", [
        ("হোম", "home", "bxs-home"),
        ("রুটিন", "routine", "bxs-calendar"),
        ("শিট ও নোট", "sheet", "bxs-file-pdf"),
        ("বাড়ির কাজ", "hw", "bxs-edit"),
        ("কুইজ", "quiz", "bxs-timer"),
    ]),
    ("আমার হিসাব", [
        ("ফলাফল", "result", "bxs-trophy"),
        ("পরীক্ষার রুটিন", "xm_schedule", "bxs-calendar-event"),
        ("হাজিরা", "attendance", "bxs-user-check"),
        ("বেতন", "fees", "bxs-wallet"),
        ("আইডি কার্ড", "card", "bxs-id-card"),
    ]),
    ("যোগাযোগ", [
        ("নোটিশ", "notice", "bxs-megaphone"),
        ("বার্তা", "message", "bxs-envelope", "messages"),
        ("ছুটির আবেদন", "leave", "bxs-calendar-minus"),
        ("মতামত", "feedback", "bxs-star"),
    ]),
]

TEACHER = [
    ("", [
        ("ড্যাশবোর্ড", "home", "bxs-dashboard"),
        ("রুটিন", "routine", "bxs-calendar"),
        ("শিক্ষার্থীরা", "your_student", "bxs-group"),
    ]),
    ("ক্লাসের কাজ", [
        ("হাজিরা", "attendance", "bxs-user-check"),
        ("মার্কস প্রদান", "add_mark", "bxs-pencil"),
        ("শিট ও নোট", "note", "bxs-file-pdf"),
        ("বাড়ির কাজ", "hw", "bxs-edit", "homework"),
        ("কুইজ", "quiz", "bxs-timer"),
    ]),
    ("যোগাযোগ", [
        ("নোটিশ", "notice", "bxs-megaphone"),
        ("বার্তা", "msg", "bxs-envelope", "messages"),
        ("ছুটির আবেদন", "apply_leave", "bxs-calendar-minus"),
        ("ওয়ালেট", "wallet", "bxs-wallet"),
    ]),
]

# (label, page, icon, badge, permission)
OFFICE = [
    ("", [
        ("সারসংক্ষেপ", "home", "bxs-dashboard", "", ""),
        ("অনুমোদন", "approvals", "bxs-user-check", "approvals", "users.change_student"),
        ("ভর্তির আগ্রহ", "enquiries", "bxs-phone-call", "enquiries", "website.change_contactmessage"),
        ("নতুন ভর্তি", "admit", "bxs-user-plus", "", "users.add_student"),
    ]),
    ("মানুষ", [
        ("শিক্ষার্থী", "students", "bxs-graduation", "", "users.view_student"),
        ("শিক্ষক", "teachers", "bxs-chalkboard", "", "users.view_teacher"),
        ("অভিভাবক", "guardians", "bxs-group", "", "users.view_guardian"),
    ]),
    ("পড়াশোনা", [
        ("হাজিরা", "attendance", "bxs-calendar-check", "", "attendance.view_attendance"),
        ("ক্লাস রুটিন", "routine", "bxs-calendar", "", "users.view_makebatch"),
        ("পরীক্ষা", "exams", "bxs-spreadsheet", "", "users.view_createexam"),
        ("মেধাতালিকা", "merit", "bxs-trophy", "", "users.view_marksofstudent"),
    ]),
    ("টাকা-পয়সা", [
        ("বেতন ও ফি", "fees", "bxs-wallet", "", "fees.view_fee"),
        ("আয়-ব্যয়", "accounts", "bxs-bar-chart-alt-2", "", "fees.view_expense"),
    ]),
    ("যোগাযোগ", [
        ("নোটিশ বোর্ড", "notices", "bxs-megaphone", "", "website.view_announcement"),
        ("বার্তা পাঠান", "messages", "bxs-envelope", "", "users.add_messageforstudent"),
        ("ছুটির আবেদন", "leaves", "bxs-calendar-minus", "leaves", "users.view_applyforleave"),
        ("মতামত", "feedback", "bxs-star", "", "users.view_studetfeedback"),
    ]),
]


def _rows(items, link):
    return [
        {"label": item[0], "url": link(item[1]), "icon": item[2], "badge": item[3] if len(item) > 3 else ""}
        for item in items
    ]


def menu_for(user, child=None):
    """[{title, items}] of the panel this person uses. ``child`` is set while a guardian looks at one child."""
    if user.role == "teacher":
        return [{"title": t, "items": _rows(i, lambda p: reverse("teacher_dashb", args=[p]))} for t, i in TEACHER]
    if user.role == "student":
        return [{"title": t, "items": _rows(i, lambda p: reverse("student_dashb", args=[p]))} for t, i in STUDENT]
    if user.role == "guardian":
        groups = [{"title": "", "items": _rows(
            [("সন্তানদের খবর", "home", "bxs-home"), ("নোটিশ", "notice", "bxs-megaphone")],
            lambda p: reverse("guardian_dashb", args=[p]),
        )}]
        if child:
            from home.views.student import SHARED_PAGES
            lines = [item for _, items in STUDENT for item in items if item[1] in SHARED_PAGES]
            groups.append({"title": str(child), "items": _rows(
                lines, lambda p: reverse("guardian_child", args=[child.pk, p])
            )})
        return groups
    if user.is_staff:
        groups = []
        for title, items in OFFICE:
            allowed = [item for item in items if not item[4] or user.has_perm(item[4])]
            if allowed:
                groups.append({"title": title, "items": _rows(allowed, lambda p: reverse("office", args=[p]))})
        return groups
    return []


def mark_active(groups, path):
    """Sets ``active`` on the longest matching menu line and returns that line."""
    rows = [row for group in groups for row in group["items"]]
    matches = [row for row in rows if path == row["url"] or path.startswith(row["url"] + "/")]
    best = max(matches, key=lambda row: len(row["url"]), default=None)
    for row in rows:
        row["active"] = row is best
    return best
