"""
Automated tests for the Class+ attendance system.

Run them with:

    python manage.py test core

They cover: registration/profile with class + section, creating sessions,
QR generation and scanning, the Revision + Engagement quiz workflow, the
"one record per lecture" rule, the teacher register, teacher/student data
isolation and the attendance percentage.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import (
    Attendance,
    AttendanceSession,
    Question,
    Quiz,
    Student,
    Teacher,
)

PASSWORD = "pass12345"


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def make_student(username, roll, student_class="SE", section="A"):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        first_name=username.capitalize(),
        last_name="Student",
    )
    return Student.objects.create(
        user=user,
        student_id=roll,
        student_class=student_class,
        section=section,
    )


def make_teacher(username, teacher_id):
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        first_name=username.capitalize(),
        last_name="Teacher",
    )
    return Teacher.objects.create(user=user, teacher_id=teacher_id)


def add_question(quiz):
    return Question.objects.create(
        quiz=quiz,
        question_text="2 + 2 = ?",
        option_a="4",
        option_b="3",
        option_c="5",
        option_d="6",
        correct_option="A",
    )


def make_draft_revision_quiz(teacher, subject):
    """An unpublished Revision Quiz with one question (needed by the view)."""
    quiz = Quiz.objects.create(
        title=f"Revision {subject}",
        subject=subject,
        teacher=teacher,
        quiz_type="revision",
        active=False,
    )
    add_question(quiz)
    return quiz


def make_session(teacher, subject="Maths", student_class="SE", section="A",
                 date=None):
    """
    A ready lecture: AttendanceSession + published Revision Quiz +
    published Engagement Quiz. Returns (session, revision, engagement).
    """
    session = AttendanceSession.objects.create(
        subject=subject,
        student_class=student_class,
        section=section,
        teacher=teacher,
        session_code=f"code-{AttendanceSession.objects.count()}-{subject}",
        date=date or timezone.localdate(),
    )
    revision = Quiz.objects.create(
        title=f"Revision {subject}",
        subject=subject,
        teacher=teacher,
        quiz_type="revision",
        attendance_session=session,
        active=True,
    )
    add_question(revision)
    engagement = Quiz.objects.create(
        title=f"Engagement {subject}",
        subject=subject,
        teacher=teacher,
        quiz_type="engagement",
        attendance_session=session,
        active=True,
    )
    add_question(engagement)
    return session, revision, engagement


class ClassPlusTestCase(TestCase):

    def login(self, username):
        self.client.logout()
        self.assertTrue(
            self.client.login(username=username, password=PASSWORD)
        )

    def submit_quiz(self, quiz):
        data = {f"question_{q.id}": "A" for q in quiz.question_set.all()}
        return self.client.post(
            reverse("attempt_quiz", args=[quiz.id]), data
        )

    def complete_lecture(self, username, revision, engagement):
        """Student submits the Revision quiz and then the Engagement quiz."""
        self.login(username)
        self.submit_quiz(revision)
        self.submit_quiz(engagement)


# ------------------------------------------------------------------
# 1 + 2: student registration and profile
# ------------------------------------------------------------------

class StudentRegistrationTests(ClassPlusTestCase):

    def test_registration_saves_class_and_section(self):
        response = self.client.post(reverse("student_register"), {
            "full_name": "Riya Sharma",
            "email": "riya@example.com",
            "username": "riya",
            "student_id": "101",
            "password": PASSWORD,
            "student_class": "  SE  ",
            "section": "b",
        })
        self.assertRedirects(
            response, reverse("student_dashboard"),
            fetch_redirect_response=False
        )
        student = Student.objects.get(student_id="101")
        self.assertEqual(student.student_class, "SE")
        self.assertEqual(student.section, "B")  # stored upper case
        self.assertEqual(student.user.get_full_name(), "Riya Sharma")

    def test_registration_requires_class_and_section(self):
        response = self.client.post(reverse("student_register"), {
            "full_name": "Riya Sharma",
            "email": "riya@example.com",
            "username": "riya",
            "student_id": "101",
            "password": PASSWORD,
            "student_class": "",
            "section": "",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="riya").exists())
        self.assertFalse(Student.objects.exists())

    def test_registration_page_loads(self):
        response = self.client.get(reverse("student_register"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="student_class"')
        self.assertContains(response, 'name="section"')

    def test_edit_profile_updates_class_and_section(self):
        student = make_student("amit", "7", "SE", "A")
        self.login("amit")
        response = self.client.post(reverse("edit_student_details"), {
            "full_name": "Amit Kumar",
            "email": "amit@example.com",
            "student_id": "7",
            "student_class": "TE",
            "section": "c",
        })
        self.assertRedirects(
            response, reverse("student_dashboard"),
            fetch_redirect_response=False
        )
        student.refresh_from_db()
        self.assertEqual(student.student_class, "TE")
        self.assertEqual(student.section, "C")
        self.assertEqual(student.user.first_name, "Amit")

    def test_edit_profile_page_shows_class_and_section(self):
        make_student("amit", "7", "SE", "A")
        self.login("amit")
        response = self.client.get(reverse("edit_student_details"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="SE"')
        self.assertContains(response, 'value="A"')


# ------------------------------------------------------------------
# 3 + 4 + 5: sessions, QR generation, QR scanning
# ------------------------------------------------------------------

class SessionAndQrTests(ClassPlusTestCase):

    def setUp(self):
        self.teacher = make_teacher("tina", "T1")

    def test_teacher_creates_sessions_for_different_classes(self):
        make_draft_revision_quiz(self.teacher, "Maths")
        make_draft_revision_quiz(self.teacher, "Maths")
        self.login("tina")

        r1 = self.client.post(reverse("create_attendance_session"), {
            "student_class": "SE", "section": "a", "subject": "Maths",
        })
        r2 = self.client.post(reverse("create_attendance_session"), {
            "student_class": "TE", "section": "B", "subject": "Maths",
        })
        self.assertEqual(r1.status_code, 302)
        self.assertEqual(r2.status_code, 302)

        sessions = AttendanceSession.objects.order_by("id")
        self.assertEqual(sessions.count(), 2)
        first, second = sessions
        self.assertEqual(
            (first.student_class, first.section, first.subject),
            ("SE", "A", "Maths"),
        )
        self.assertEqual(
            (second.student_class, second.section, second.subject),
            ("TE", "B", "Maths"),
        )
        self.assertEqual(first.teacher, self.teacher)
        self.assertEqual(first.date, timezone.localdate())
        self.assertNotEqual(first.session_code, second.session_code)
        self.assertRedirects(
            r1, reverse("attendance_qr", args=[first.id]),
            fetch_redirect_response=False
        )

    def test_session_requires_class_section_subject(self):
        make_draft_revision_quiz(self.teacher, "Maths")
        self.login("tina")
        response = self.client.post(reverse("create_attendance_session"), {
            "student_class": "", "section": "A", "subject": "Maths",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please enter Class, Section and Subject")
        self.assertEqual(AttendanceSession.objects.count(), 0)

    def test_session_needs_revision_quiz(self):
        self.login("tina")
        response = self.client.post(reverse("create_attendance_session"), {
            "student_class": "SE", "section": "A", "subject": "Maths",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revision Quiz")
        self.assertEqual(AttendanceSession.objects.count(), 0)

    def test_qr_page_and_image(self):
        session, _, _ = make_session(self.teacher)
        self.login("tina")
        page = self.client.get(reverse("attendance_qr", args=[session.id]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(
            page, reverse("attendance_qr_image", args=[session.id])
        )
        image = self.client.get(
            reverse("attendance_qr_image", args=[session.id])
        )
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/png")
        self.assertTrue(image.content.startswith(b"\x89PNG"))

    def test_other_teacher_cannot_get_qr_image(self):
        session, _, _ = make_session(self.teacher)
        make_teacher("omar", "T2")
        self.login("omar")
        image = self.client.get(
            reverse("attendance_qr_image", args=[session.id])
        )
        self.assertEqual(image.status_code, 404)

    def test_scan_redirects_to_revision_quiz_and_marks_nothing(self):
        session, revision, _ = make_session(self.teacher)
        make_student("sam", "1")
        self.login("sam")
        response = self.client.get(
            reverse("scan_attendance", args=[session.id])
        )
        self.assertRedirects(
            response, reverse("attempt_quiz", args=[revision.id]),
            fetch_redirect_response=False
        )
        self.assertEqual(Attendance.objects.count(), 0)


# ------------------------------------------------------------------
# 4 + 6 + 7 + 8: the Revision + Engagement workflow
# ------------------------------------------------------------------

class WorkflowTests(ClassPlusTestCase):

    def setUp(self):
        self.teacher = make_teacher("tina", "T1")
        self.student = make_student("sam", "1", "SE", "A")

    def test_attendance_only_after_both_quizzes(self):
        session, revision, engagement = make_session(self.teacher)
        self.login("sam")

        # Scan only
        self.client.get(reverse("scan_attendance", args=[session.id]))
        self.assertEqual(Attendance.objects.count(), 0)

        # Engagement quiz is blocked until the revision quiz is submitted
        blocked = self.client.get(
            reverse("attempt_quiz", args=[engagement.id])
        )
        self.assertContains(blocked, "Revision Quiz first")
        self.submit_quiz(engagement)
        self.assertEqual(Attendance.objects.count(), 0)

        # Revision quiz only -> still not present
        self.submit_quiz(revision)
        self.assertEqual(Attendance.objects.count(), 0)

        # Engagement quiz too -> present, linked to THIS session
        self.submit_quiz(engagement)
        self.assertEqual(Attendance.objects.count(), 1)
        record = Attendance.objects.get()
        self.assertEqual(record.session, session)
        self.assertEqual(record.student, self.student)
        self.assertTrue(record.status)
        self.assertEqual(record.subject, "Maths")
        self.assertEqual(record.date, session.date)

    def test_duplicate_submissions_do_not_duplicate_attendance(self):
        session, revision, engagement = make_session(self.teacher)
        self.complete_lecture("sam", revision, engagement)
        # submit / open again several times
        self.submit_quiz(engagement)
        self.submit_quiz(revision)
        self.client.get(reverse("attempt_quiz", args=[engagement.id]))
        self.assertEqual(
            Attendance.objects.filter(
                student=self.student, session=session
            ).count(),
            1,
        )

    def test_database_blocks_duplicate_record_for_same_session(self):
        session, _, _ = make_session(self.teacher)
        Attendance.objects.create(
            student=self.student, session=session,
            subject="Maths", date=session.date
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Attendance.objects.create(
                    student=self.student, session=session,
                    subject="Maths", date=session.date
                )

    def test_two_lectures_same_subject_same_day_are_separate(self):
        s1, rev1, eng1 = make_session(self.teacher, "Maths")
        s2, rev2, eng2 = make_session(self.teacher, "Maths")
        self.assertEqual(s1.date, s2.date)

        self.complete_lecture("sam", rev1, eng1)
        self.complete_lecture("sam", rev2, eng2)

        records = Attendance.objects.filter(student=self.student)
        self.assertEqual(records.count(), 2)
        self.assertEqual(
            set(records.values_list("session_id", flat=True)),
            {s1.id, s2.id},
        )

    def test_attending_one_of_two_lectures_leaves_other_absent(self):
        s1, rev1, eng1 = make_session(self.teacher, "Maths")
        s2, _, _ = make_session(self.teacher, "Maths")
        self.complete_lecture("sam", rev1, eng1)

        response = self.client.get(reverse("attendance"))
        self.assertEqual(response.context["total_lectures"], 2)
        self.assertEqual(response.context["lectures_attended"], 1)
        self.assertEqual(response.context["lectures_missed"], 1)
        statuses = {
            row["present"] for row in response.context["records"]
        }
        self.assertEqual(statuses, {True, False})

    def test_publish_engagement_quiz_to_a_session(self):
        session, revision, _ = make_session(self.teacher)
        draft = Quiz.objects.create(
            title="Engagement draft",
            subject="Maths",
            teacher=self.teacher,
            quiz_type="engagement",
            active=False,
        )
        add_question(draft)
        self.login("tina")
        response = self.client.post(
            reverse("publish_quiz", args=[draft.id]),
            {"attendance_session": session.id},
        )
        self.assertEqual(response.status_code, 302)
        draft.refresh_from_db()
        self.assertTrue(draft.active)
        self.assertEqual(draft.attendance_session, session)

    def test_student_of_other_section_cannot_mark_attendance(self):
        session, revision, engagement = make_session(
            self.teacher, student_class="SE", section="A"
        )
        make_student("bob", "2", "SE", "B")
        self.login("bob")

        scan = self.client.get(reverse("scan_attendance", args=[session.id]))
        self.assertEqual(scan.status_code, 200)
        self.assertContains(scan, "Attendance Not Marked")

        quiz_page = self.client.get(reverse("attempt_quiz", args=[revision.id]))
        self.assertContains(quiz_page, "This lecture is for Class SE, Section A")
        self.submit_quiz(revision)
        self.submit_quiz(engagement)
        self.assertEqual(Attendance.objects.count(), 0)


# ------------------------------------------------------------------
# 10 + 11 + 12: teacher register
# ------------------------------------------------------------------

class TeacherRegisterTests(ClassPlusTestCase):

    def setUp(self):
        self.teacher = make_teacher("tina", "T1")
        self.other_teacher = make_teacher("omar", "T2")
        self.s1 = make_student("a1", "1", "SE", "A")
        self.s2 = make_student("a2", "2", "SE", "A")
        self.s3 = make_student("a3", "10", "SE", "A")
        self.other_section = make_student("b1", "3", "SE", "B")
        self.other_class = make_student("c1", "4", "TE", "A")

    def test_register_lists_present_and_absent_students_of_class_only(self):
        session, revision, engagement = make_session(self.teacher)
        self.complete_lecture("a1", revision, engagement)

        self.login("tina")
        response = self.client.get(
            reverse("attendance_register_session", args=[session.id])
        )
        self.assertEqual(response.status_code, 200)

        rows = response.context["rows"]
        self.assertEqual([r["roll"] for r in rows], ["1", "2", "10"])
        status = {r["roll"]: r["present"] for r in rows}
        self.assertEqual(status, {"1": True, "2": False, "10": False})
        for r in rows:
            self.assertEqual(r["student_class"], "SE")
            self.assertEqual(r["section"], "A")

        self.assertEqual(response.context["total_students"], 3)
        self.assertEqual(response.context["present_students"], 1)
        self.assertEqual(response.context["absent_students"], 2)
        self.assertEqual(response.context["attendance_percentage"], 33.3)
        self.assertContains(response, "Absent")
        self.assertContains(response, "Present")

    def test_students_with_no_attendance_are_absent(self):
        session, _, _ = make_session(self.teacher)
        self.login("tina")
        response = self.client.get(
            reverse("attendance_register_session", args=[session.id])
        )
        self.assertEqual(response.context["present_students"], 0)
        self.assertEqual(response.context["absent_students"], 3)
        self.assertEqual(response.context["attendance_percentage"], 0)

    def test_teacher_can_view_previous_dates(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        old, _, _ = make_session(
            self.teacher, "Physics", date=yesterday
        )
        today, _, _ = make_session(self.teacher, "Maths")

        self.login("tina")
        response = self.client.get(
            reverse("attendance_register"),
            {"date": yesterday.strftime("%Y-%m-%d")},
        )
        self.assertEqual(response.status_code, 200)
        sessions = [r["session"] for r in response.context["session_rows"]]
        self.assertEqual(sessions, [old])
        self.assertContains(response, "Physics")

        # Today's page still shows today's session (nothing overwritten)
        response = self.client.get(reverse("attendance_register"))
        sessions = [r["session"] for r in response.context["session_rows"]]
        self.assertEqual(sessions, [today])
        self.assertIn(yesterday, response.context["recent_dates"])

    def test_register_shows_class_section_subject_per_session(self):
        make_session(self.teacher, "Maths", "SE", "A")
        make_session(self.teacher, "Physics", "SE", "B")
        self.login("tina")
        response = self.client.get(reverse("attendance_register"))
        rows = response.context["session_rows"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            {(r["session"].subject, r["session"].section) for r in rows},
            {("Maths", "A"), ("Physics", "B")},
        )
        # SE-B session only counts the single SE-B student
        physics = [r for r in rows if r["session"].subject == "Physics"][0]
        self.assertEqual(physics["total"], 1)

    def test_invalid_date_is_handled(self):
        self.login("tina")
        response = self.client.get(
            reverse("attendance_register"), {"date": "not-a-date"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid date")

    def test_teacher_cannot_see_another_teachers_sessions(self):
        session, _, _ = make_session(self.teacher)

        self.login("omar")
        # list for that date is empty
        response = self.client.get(
            reverse("attendance_register"),
            {"date": session.date.strftime("%Y-%m-%d")},
        )
        self.assertEqual(response.context["session_rows"], [])
        # direct URL is refused
        response = self.client.get(
            reverse("attendance_register_session", args=[session.id])
        )
        self.assertRedirects(
            response, reverse("attendance_register"),
            fetch_redirect_response=False
        )

    def test_students_cannot_open_teacher_register(self):
        session, _, _ = make_session(self.teacher)
        self.login("a1")
        for url in (
            reverse("attendance_register"),
            reverse("attendance_register_session", args=[session.id]),
        ):
            response = self.client.get(url)
            self.assertRedirects(
                response, reverse("home"), fetch_redirect_response=False
            )

    def test_register_requires_login(self):
        response = self.client.get(reverse("attendance_register"))
        self.assertEqual(response.status_code, 302)


# ------------------------------------------------------------------
# 13 + 14: student attendance dashboard
# ------------------------------------------------------------------

class StudentAttendanceTests(ClassPlusTestCase):

    def setUp(self):
        self.teacher = make_teacher("tina", "T1")
        self.sam = make_student("sam", "1", "SE", "A")
        self.ann = make_student("ann", "2", "SE", "A")
        self.zed = make_student("zed", "3", "TE", "C")

    def test_student_sees_only_own_attendance(self):
        s1, rev1, eng1 = make_session(self.teacher, "Maths")
        self.complete_lecture("sam", rev1, eng1)

        # Ann attended nothing -> sees the lecture as Absent, not Sam's Present
        self.login("ann")
        response = self.client.get(reverse("attendance"))
        rows = response.context["records"]
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["present"])
        self.assertEqual(response.context["lectures_attended"], 0)

        # Zed is in another class: sees nothing from this session
        self.login("zed")
        response = self.client.get(reverse("attendance"))
        self.assertEqual(response.context["records"], [])
        self.assertEqual(response.context["total_lectures"], 0)

    def test_attendance_table_details(self):
        session, revision, engagement = make_session(
            self.teacher, "Maths", "SE", "A"
        )
        self.complete_lecture("sam", revision, engagement)
        response = self.client.get(reverse("attendance"))
        row = response.context["records"][0]
        self.assertEqual(row["date"], session.date)
        self.assertEqual(row["student_class"], "SE")
        self.assertEqual(row["section"], "A")
        self.assertEqual(row["subject"], "Maths")
        self.assertEqual(row["teacher"], "Tina Teacher")
        self.assertTrue(row["present"])
        self.assertContains(response, "Present")

    def test_percentage_is_calculated_correctly(self):
        lectures = [make_session(self.teacher, f"Sub{i}") for i in range(3)]
        # attend 2 of 3
        self.complete_lecture("sam", lectures[0][1], lectures[0][2])
        self.complete_lecture("sam", lectures[1][1], lectures[1][2])

        response = self.client.get(reverse("attendance"))
        self.assertEqual(response.context["total_lectures"], 3)
        self.assertEqual(response.context["lectures_attended"], 2)
        self.assertEqual(response.context["lectures_missed"], 1)
        self.assertEqual(response.context["attendance_percentage"], 66.7)

        dashboard = self.client.get(reverse("student_dashboard"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.context["total_lectures"], 3)
        self.assertEqual(dashboard.context["lectures_attended"], 2)
        self.assertEqual(dashboard.context["lectures_missed"], 1)
        self.assertEqual(dashboard.context["attendance_percentage"], 66.7)

    def test_no_lectures_gives_zero_percent(self):
        self.login("sam")
        response = self.client.get(reverse("attendance"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["attendance_percentage"], 0)
        self.assertEqual(response.context["total_lectures"], 0)

    def test_legacy_student_without_class_sees_only_attended(self):
        make_student("old", "9", "", "")
        session, revision, engagement = make_session(
            self.teacher, "Maths", "", ""
        )
        make_session(self.teacher, "Physics", "SE", "A")  # not theirs
        self.complete_lecture("old", revision, engagement)
        response = self.client.get(reverse("attendance"))
        self.assertTrue(response.context["class_missing"])
        self.assertEqual(response.context["total_lectures"], 1)
        self.assertEqual(response.context["lectures_attended"], 1)

    def test_separate_dates_are_separate_entries(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        old, rev1, eng1 = make_session(self.teacher, "Maths", date=yesterday)
        new, rev2, eng2 = make_session(self.teacher, "Maths")
        self.complete_lecture("sam", rev1, eng1)
        self.complete_lecture("sam", rev2, eng2)
        response = self.client.get(reverse("attendance"))
        dates = [row["date"] for row in response.context["records"]]
        self.assertEqual(dates, [new.date, old.date])  # newest first


# ------------------------------------------------------------------
# 15: existing login / dashboards still work
# ------------------------------------------------------------------

class ExistingFeatureTests(ClassPlusTestCase):

    def test_student_login_and_dashboard(self):
        make_student("sam", "1")
        response = self.client.post(reverse("student_login"), {
            "username": "sam", "password": PASSWORD,
        })
        self.assertRedirects(
            response, reverse("student_dashboard"),
            fetch_redirect_response=False
        )
        dashboard = self.client.get(reverse("student_dashboard"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, "Lectures Missed")
        for name in ("attendance", "edit_student_details", "scan_qr",
                     "student_quizzes", "quiz_history", "student_engagement"):
            self.assertEqual(
                self.client.get(reverse(name)).status_code, 200, name
            )

    def test_student_login_rejects_wrong_password(self):
        make_student("sam", "1")
        response = self.client.post(reverse("student_login"), {
            "username": "sam", "password": "wrong",
        })
        self.assertEqual(response.status_code, 200)

    def test_teacher_registration_login_and_dashboard(self):
        response = self.client.post(reverse("teacher_register"), {
            "teacher_name": "Tina Roy",
            "email": "tina@example.com",
            "username": "tina",
            "teacher_id": "T9",
            "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Teacher.objects.filter(teacher_id="T9").exists())

        self.client.logout()
        response = self.client.post(reverse("teacher_login"), {
            "username": "tina", "password": PASSWORD,
        })
        self.assertRedirects(
            response, reverse("teacher_dashboard"),
            fetch_redirect_response=False
        )
        dashboard = self.client.get(reverse("teacher_dashboard"))
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, reverse("attendance_register"))
        for name in ("create_attendance_session", "attendance_register",
                     "manage_quizzes", "create_quiz", "teacher_engagement",
                     "edit_teacher_details"):
            self.assertEqual(
                self.client.get(reverse(name)).status_code, 200, name
            )

    def test_quiz_creation_still_works(self):
        make_teacher("tina", "T1")
        self.login("tina")
        response = self.client.post(reverse("create_quiz"), {
            "title": "Quiz 1", "subject": "Maths", "quiz_type": "revision",
        })
        self.assertEqual(response.status_code, 302)
        quiz = Quiz.objects.get(title="Quiz 1")
        response = self.client.post(reverse("add_question", args=[quiz.id]), {
            "question_text": "Q?", "option_a": "1", "option_b": "2",
            "option_c": "3", "option_d": "4", "correct_option": "A",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Question.objects.filter(quiz=quiz).count(), 1)
