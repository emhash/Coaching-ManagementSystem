<h2 align='center'>Coaching Center Management Software, A complete project for manage coaching."</h2>


<h3 align='center'>About My PROJECT 4.0 --->> </h3>
<p>This project is basically for Coaching institution including Its Management software. The site is running online and this site is created with professional look UI</p>

Django project 2023 | Python
✔ Live Demo: <a href='https://coachings.pythonanywhere.com/'> Demo</a>

<h2 align='center'>
Teacher Dashboard's demo of few part.
</h2>
<div class="image-container">
<p align='center'>
    <img alt="demo" width="500" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/9ba5715d-65b4-42ee-b6e4-55336ea7495c">
 <img alt="demo" width="500" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/3f43ce73-24e5-4121-8a1f-60938e95a96a">
  <img alt="demo" width="500" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/c039cf50-6e80-45b4-a5d2-653a137d31bc">
    <img alt="demo" width="500" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/beb7b460-e5ee-429c-8cbc-677b12a3e971">
    <img alt="demo" width="500" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/c1f1eeb4-f2c9-4b65-b238-0eaf135c4be2">
    
</p>
</div>


<h2 align='center'>
Main website home page demo
</h2>
<div class="image-container">
<p align='center'>
    <img alt="demo" width="100%" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/843df303-e27f-4c1d-8a50-509a15e90dad">
    <img alt="demo" width="100%" src="https://github.com/emhash/Madrasah-Website-Django/assets/109217697/1c656483-a83c-471a-a217-1541b9467607">
</p>
</div>

</div>

## Features

| Who | Can do |
|---|---|
| Visitor | Classes, batches with free seats, how to join, notice board, sample MCQ, teachers, good results, gallery, reviews, FAQ, blog, contact form |
| Student | Weekly routine, notes, homework, timed quiz, results with progress and position, attendance, fees with receipts, ID card, notices, messages, leave note, feedback |
| Guardian | The same pages for each linked child, and office notices |
| Teacher | Attendance and monthly sheet, marks for a whole class, notes, homework check, quiz with automatic marking, notices, one page per student, leave, wallet |
| Office | Enquiries, approval, admission at the desk, students, routine with clash check, exams and merit list, fees, receipts, salaries, expenses, notice board, messages, leave, feedback, Excel (CSV) export, WhatsApp reminders |

The office panel opens at `/office/` for every account with "staff status". Staff see only the pages their Django
permissions allow. Rare settings (classes, subjects, shifts, website texts) are in the admin panel at `/admin/`.

Builds with Django, Python, HTML, CSS and JS.

## Run it

Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then change SECRET_KEY
python manage.py migrate
python manage.py setup_client cscz                     # name, phone, address and texts of the client
python manage.py createsuperuser
python manage.py runserver
```

**Just want to look around?** With an empty database, run `python manage.py demo_data` after `migrate` instead of the
last three steps. It adds invented people and prints four demo logins. Works only with `DEBUG=True`.

**You already have a database:** back it up and run `migrate`. Nothing is lost. The database is no longer in Git, so
after switching to this branch bring the old one back once with `git show master:db.sqlite3 > db.sqlite3`.

Tests: `python manage.py test --buffer`

## Where things are

```
home/        website and panels
  views/     public, account, student, teacher, guardian, files; office/ has people, study, money, talk
  navigation.py   the side menu of every panel
  forms.py   every form; services.py: admission, results and quiz rules
  templatetags/panel.py   the building blocks of the pages, see below
users/       accounts and all coaching models
attendance/  daily register, monthly sheet, leave notes      fees/   fees, payments, salaries, expenses
website/     site texts, notices, FAQ, gallery, blog, contact; clients/<name>.json holds one client's content
core/        helpers with no coaching code inside
templates/panel/base.html   the frame of all four panels       templates/components/   shared parts
static/css/  panel.css: all panels, style.css: website, lin.css: login
```

**One design for every panel.** Pages are made from the same parts, so they stay alike:

```django
{% extends 'panel/base.html' %}
{% block title %}বেতন{% endblock %}
{% block content %}
{% stat "মোট বাকি" due|money "bxs-wallet" "bad" %}
{% box "সব হিসাব" icon="bxs-receipt" search=True %}
  <table class="table">...</table>            {# becomes cards on a phone by itself #}
  {% empty "এখনো কিছু নেই।" %}
{% endbox %}
{% endblock %}
```

Colours of a panel are the variables at the top of `panel.css` (`.teacher`, `.office`, `body.dark`).

**Add a page:** write one function in `home/views/student.py`, `teacher.py` or `office/`, add it to `PAGES`, add a line
in `navigation.py`, add a template.

## Use parts in another project

| Copy | You get |
|---|---|
| `core/text.py`, `core/grading.py`, `core/schedule.py` | BD phone and Bangla digits, SSC/HSC grade and GPA, routine clash check. Plain Python |
| `core/html.py`, `core/validators.py`, `core/templatetags/ui.py` | Safe rich text, upload checks, `bn`, `money`, `clock`, `ago` filters |
| `users/backends.py` | Login with email or phone |
| `home/decorators.py` | `@role_required("teacher")` |
| `attendance/`, `fees/` | Whole apps; they only need a `Student` and `Teacher` model |
| `core/exports.py`, `core/sms.py` | Excel-safe CSV with Bangla, pluggable SMS |
| `templates/panel/`, `templates/components/`, `home/templatetags/panel.py`, `home/navigation.py`, `static/css/panel.css`, `static/js/panel.js` | The whole dashboard frame: menu, dark mode, boxes, tables, forms, quiz timer |

**New client:** copy `website/clients/cscz.json`, change the texts, run `python manage.py setup_client <name>`.
Everything can also be edited in the admin panel.

## Going live

- `.env`: `DEBUG=False`, a new `SECRET_KEY`, your domain in `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- Run `python manage.py collectstatic`.
- Do **not** map `/media/` in the web server (on PythonAnywhere: remove that static file mapping). Django serves it and
  keeps notes, homework and leave papers private.

**Switched off until you fill them in `.env`:** "forgot password" by email (`EMAIL_HOST` and the lines below it) and
SMS (`SMS_BACKEND`, a small class for your gateway, see `core/sms.py`). WhatsApp reminders work without any setup.

Not included: online payment. bKash and Nagad payments are written down with their transaction ID.
