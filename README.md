# Coaching Center Management System

Website and management software for a coaching center, in Bangla. Built with Django 5.2 and plain CSS/JS
(no Bootstrap, no build step). The first client setup is **Creative Science & Commerce Zone (CSCZ)**, Bhatiary.

## What it does

| Who | Can do |
|---|---|
| Visitor | Read about classes and services, try a sample MCQ sheet, ask for a call back |
| Student | Routine, notes, homework submission, timed MCQ quizzes, results and mark sheet, attendance, fees, ID card |
| Guardian | The same record for each linked child, without quiz or homework submission |
| Teacher | Own routine and students, attendance, marks for a whole class at once, notes, homework, quizzes, notices, leave |
| Manager | Enquiries and trial classes, approval, desk admission, batches and seats, routine with clash check, exams, merit list, fees, receipts, salaries, expenses, notices, website content |

## Run it

Needs Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then set SECRET_KEY
python manage.py migrate
python manage.py setup_client cscz                     # website text, classes, subjects
python manage.py createsuperuser
python manage.py runserver
```

To look around with invented data, use an **empty** database and run `python manage.py seed_demo` instead of the
last three setup steps. It prints the demo logins and works only with `DEBUG=True`.

Tests: `python manage.py test --buffer`

## Upgrade from the old version

Back up `db.sqlite3` and `media/` first.

```bash
git show master:db.sqlite3 > db.sqlite3    # only if you want the old sample database
python manage.py migrate                   # copies all old rows into the new tables
python manage.py move_private_media        # moves notes, schedules and leave papers out of /media/
python manage.py setup_client cscz
```

`setup_client` switches admission off for classes CSCZ does not offer. Switch them on again under শ্রেণি.
Old quizzes arrive as drafts, because the old version never let students take them.

## Structure

```
apps/
  core/           reusable: CRUD engine, forms, phone/digit helpers, CSV, private files, SMS, template tags
  users/          accounts, profiles, sign-up, approval, policies.py (who may see whom)
  academics/      class, subject, batch, routine, notes, homework
  attendance/     daily register
  exams/          exams, marks, grading.py (GPA), merit list
  quizzes/        timed MCQ with automatic marking
  finance/        fees, payments, receipts, salaries, expenses
  communication/  notices, messages, leave, feedback
  website/        public site; clients/<name>.json holds one client's content
  dashboard/      home pages, menu (navigation.py), office screens (cruds.py)
static/css/       base.css (tokens, shared parts), panel.css, site.css
tests/
```

Views stay thin. Rules live in `services.py` (changes) and `selectors.py`/querysets (reads).

## Take parts to another project

| Copy | You get | Needs |
|---|---|---|
| `apps/core/` | Everything below that says `core` | A base template named `layouts/panel.html` (one is included) |
| `core/crud.py` + `templates/crud/` | List, search, filter, CSV, create, edit, delete from one class | An access mixin of your own |
| `core/text.py` | Bangla digits, BD phone cleaning, Bangla clock | Nothing, not even Django |
| `core/storage.py`, `core/views.py` | Private file downloads | `PRIVATE_MEDIA_ROOT` |
| `core/sms.py` | Pluggable SMS | `SMS_BACKEND` |
| `users/backends.py` | Login by email or phone | `phone_number` on the user model |
| `exams/grading.py` | SSC/HSC grade, GPA, rank | Nothing |
| `academics/schedule.py` | Time-table clash check | Nothing |
| `static/css/base.css`, `static/js/` | Design tokens, forms, OMR bubbles, quiz timer | Nothing |

A complete management screen looks like this:

```python
class ExpenseCrud(OfficeCrud):
    model = Expense
    form_class = ExpenseForm
    route = "expenses"
    search_fields = ["title"]
    filters = [Filter("খাত", "category", Expense.Category.choices)]
    columns = [Column("বিবরণ", "title"), Column("টাকা", "amount", "money")]
```

**Another client:** copy `apps/website/clients/cscz.json`, edit it, run `setup_client <name>`. For new colours
change the variables at the top of `base.css`.

## Going live

- `.env`: `DEBUG=False`, a new `SECRET_KEY`, your domain in `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- `python manage.py collectstatic`. WhiteNoise serves the static files.
- Map only `/media/` to the `media` folder. **Never** map `private_media`.
- Back up the database, `media/` and `private_media/`.

## Not included

- SMS needs a gateway. Write a class with `send(phone, text)` and set `SMS_BACKEND`; until then SMS options are hidden.
- bKash/Nagad payments are recorded by hand with the transaction ID. There is no online payment.
- Forgotten passwords are reset by the manager, not by email.

Font: Anek Bangla (OFL). Icons: Lucide (ISC). License: see `LICENSE`.
