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
| Visitor | Classes, categories, teachers, reviews, blog, contact form that reaches the admin panel |
| Student | Results with GPA and position, routine, notes, homework submission, timed quiz, attendance, fees with receipts, ID card, messages, feedback |
| Guardian | The same pages for each linked child |
| Teacher | Attendance, marks for a whole class at once, notes, homework check, quiz with automatic marking, notices, leave, wallet |
| Admin | Approval, seats, routine with clash check, exams, monthly fees in one click, payments, salaries, expenses, website texts |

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

**You already have a database:** back it up and run `migrate`. Nothing is lost. The database is no longer in Git, so
after switching to this branch bring the old one back once with `git show master:db.sqlite3 > db.sqlite3`.

Tests: `python manage.py test --buffer`

## Where things are

```
home/        website and panels
  views/     public, account, student, teacher, guardian, files (one small function per page)
  forms.py   every form; services.py: results and quiz rules
users/       accounts and all coaching models
attendance/  daily register            fees/     fees, payments, salaries, expenses
website/     site texts, blog, contact; clients/<name>.json holds one client's content
core/        helpers with no coaching code inside
templates/components/   card, table header, form, messages: used by every panel
static/css/  style.css website, d.css student and guardian, tdash.css teacher, components.css shared
```

**Add a page:** write one function in `home/views/student.py` or `teacher.py`, add it to `PAGES`, add a template.

## Use parts in another project

| Copy | You get |
|---|---|
| `core/text.py`, `core/grading.py`, `core/schedule.py` | BD phone and Bangla digits, SSC/HSC grade and GPA, routine clash check. Plain Python |
| `core/html.py`, `core/validators.py`, `core/templatetags/ui.py` | Safe rich text, upload checks, `bn`, `money`, `clock`, `ago` filters |
| `users/backends.py` | Login with email or phone |
| `home/decorators.py` | `@role_required("teacher")` |
| `attendance/`, `fees/` | Whole apps; they only need a `Student` and `Teacher` model |
| `static/js/panel.js`, `static/css/components.css` | Tables that turn into cards on phones, table search, quiz timer |

**New client:** copy `website/clients/cscz.json`, change the texts, run `python manage.py setup_client <name>`.
Everything can also be edited in the admin panel.

## Going live

- `.env`: `DEBUG=False`, a new `SECRET_KEY`, your domain in `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- Run `python manage.py collectstatic`.
- Do **not** map `/media/` in the web server (on PythonAnywhere: remove that static file mapping). Django serves it and
  keeps notes, homework and leave papers private.

Not included: SMS, online payment, password reset by email (the admin sets a new password).
