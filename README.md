# Class+ — Classroom Learning and Student Support System

Django project with student/teacher login, QR attendance, Revision + Engagement
quizzes, and (new) class/section-aware attendance with a teacher register.

## Setup (first time)

```bash
# 1. (optional but recommended) create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac / Linux

# 2. install the libraries
pip install -r requirements.txt

# 3. update the database (keeps all your existing data)
python manage.py migrate

# 4. run the automated tests (optional, takes a few seconds)
python manage.py test core

# 5. start the server
python manage.py runserver
```

To let phones open the QR code, run `python manage.py runserver 0.0.0.0:8000`,
open the teacher site using your computer's network IP, and make sure that IP
is listed in `ALLOWED_HOSTS` in `classplus/settings.py`.

### Migrations added

| File | What it does |
|---|---|
| `0009_class_section_and_attendance_session.py` | adds `student_class` / `section` to Student and AttendanceSession, and a `session` link on Attendance |
| `0010_backfill_attendance_sessions.py` | links every **existing** attendance record to its lecture session (no data is deleted) |
| `0011_attendance_session_required.py` | makes the session link mandatory and forbids duplicate (student, session) records |

You do not need to run `makemigrations`; just run `migrate`.

## How it works now

1. **Student registration / Edit Details** — now includes **Class** and **Section**.
2. **Teacher creates a session** — enters **Class, Section, Subject** (plus the
   Revision Quiz for that subject, as before). Each session stores teacher,
   class, section, subject, date and a unique code.
3. **QR** — every session has its own QR image (the old shared `attendance_qr.png`
   file, which was overwritten by each new session, is no longer used).
4. **Student scans** — goes to the Revision Quiz. Scanning alone marks nothing.
   Only students of the session's class and section can take part.
5. **Revision Quiz → Engagement Quiz** — attendance is marked **Present** only
   after both are submitted, and it is linked to that exact session.
6. **Teacher → Classroom / Attendance Register** — pick any date, see that day's
   sessions, open one to see every student of that class/section as Present or
   Absent with totals and percentage.
7. **Student → Attendance** — Total / Attended / Missed / Percentage, plus a
   date-wise table (Date, Class, Section, Subject, Teacher, Status).

## Things to know

* **Existing students** have no class/section yet. They should open
  *Edit Details* and add them. Until then they only see lectures they attended,
  and cannot mark attendance in a lecture that is for a specific class.
* **Class and Section must match** between student profile and teacher session
  (not case sensitive: "se a" = "SE A"). The forms suggest values already in use.
* **One Revision Quiz per lecture** (unchanged): create a Revision Quiz draft
  before each attendance session. For two lectures of the same subject on one
  day, create two Revision Quizzes.
* Lectures counted for a student = sessions of their class and section. A student
  who did not finish the quiz workflow is shown as Absent for that lecture.
* `core/views.py` is an old unused copy; the live code is `classplus/views.py`.

## Files modified / added

**Modified:** `core/models.py`, `classplus/views.py`, `classplus/urls.py`,
`core/admin.py`, `core/tests.py`, `core/views.py` (note comment only),
templates: `student_register.html`, `edit_student_details.html`,
`create_attendance_session.html`, `attendance_qr.html`, `attendance_success.html`,
`attempt_quiz.html`, `publish_quiz.html`, `student_dashboard.html`,
`attendance.html`, `teacher_dashboard.html`

**Added:** migrations `0009`–`0011`, templates `attendance_register.html` and
`attendance_register_session.html`, `requirements.txt`, `README.md`
