import uuid
from io import BytesIO
from datetime import datetime, timedelta
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.utils import timezone
from django.urls import reverse
import qrcode
from core.models import (
    Student,
    Attendance,
    Teacher,
    Quiz,
    Question,
    AttendanceSession,
    QuizAttempt
)
# =========================
# HELPERS (class / section / attendance)
# =========================
def _clean_class(value):
    """Trim and collapse spaces, e.g. '  SE   Comp ' -> 'SE Comp'."""
    return " ".join((value or "").split())
def _clean_section(value):
    """Sections are stored in upper case so 'a' and 'A' are the same."""
    return _clean_class(value).upper()
def _full_name(user):
    return user.get_full_name() or user.username
def _percentage(part, whole):
    """Safe percentage (one decimal). Returns 0 when there is nothing to divide."""
    if not whole:
        return 0
    return round(part * 100 / whole, 1)
def _roll_sort_key(student):
    """Sort roll numbers naturally: 2, 10, 101, then text like 'A12'."""
    roll = student.student_id or ""
    if roll.isdecimal():
        return (0, int(roll), roll)
    return (1, 0, roll.lower())
def _class_section_options():
    """Existing classes / sections, used as suggestions in the forms."""
    classes = set()
    sections = set()
    for model in (Student, AttendanceSession):
        for c, sec in model.objects.values_list("student_class", "section").distinct():
            if c:
                classes.add(c)
            if sec:
                sections.add(sec)
    return sorted(classes, key=str.lower), sorted(sections, key=str.lower)
def _student_in_session(student, session):
    """
    A student may only take part in lectures of their own class and section.
    Old sessions created before this feature have no class/section: open to all.
    """
    if not session.student_class and not session.section:
        return True
    return (
        student.student_class.lower() == session.student_class.lower()
        and student.section.lower() == session.section.lower()
    )
def _mark_present(student, session):
    """
    Mark a student Present for ONE specific session.
    Safe to call many times: the (student, session) pair is unique, so a
    duplicate submission can never create a second record.
    """
    record, created = Attendance.objects.get_or_create(
        student=student,
        session=session,
        defaults={
            "subject": session.subject,
            "date": session.date,
            "status": True,
        }
    )
    if not record.status:
        record.status = True
        record.save(update_fields=["status"])
    return record
def _build_session_register(session):
    """
    Full register of one session: EVERY student of the session's class and
    section, marked Present if they completed the workflow, otherwise Absent.
    """
    students = sorted(
        Student.objects.filter(
            student_class__iexact=session.student_class,
            section__iexact=session.section
        ).select_related("user"),
        key=_roll_sort_key
    )
    present_ids = set(
        Attendance.objects.filter(
            session=session,
            status=True
        ).values_list("student_id", flat=True)
    )
    rows = [
        {
            "roll": student.student_id,
            "name": _full_name(student.user),
            "student_class": student.student_class,
            "section": student.section,
            "present": student.id in present_ids,
        }
        for student in students
    ]
    total = len(rows)
    present = sum(1 for row in rows if row["present"])
    return {
        "rows": rows,
        "total": total,
        "present": present,
        "absent": total - present,
        "percentage": _percentage(present, total),
    }
def _student_attendance_data(student):
    """
    Lecture-wise attendance of ONE student.
    Lectures = sessions held for the student's class and section, plus any
    session the student actually attended. Present if a record exists.
    """
    attended_ids = set(
        Attendance.objects.filter(
            student=student,
            status=True
        ).values_list("session_id", flat=True)
    )
    if student.student_class or student.section:
        condition = Q(
            student_class__iexact=student.student_class,
            section__iexact=student.section
        ) | Q(id__in=attended_ids)
    else:
        # Class/section not set yet: we only know the lectures they attended.
        condition = Q(id__in=attended_ids)
    sessions = AttendanceSession.objects.filter(condition).select_related(
        "teacher__user"
    ).order_by("-date", "-created_at", "-id")
    rows = [
        {
            "date": session.date,
            "student_class": session.student_class,
            "section": session.section,
            "subject": session.subject,
            "teacher": _full_name(session.teacher.user),
            "present": session.id in attended_ids,
        }
        for session in sessions
    ]
    total = len(rows)
    attended = sum(1 for row in rows if row["present"])
    return {
        "rows": rows,
        "total_lectures": total,
        "lectures_attended": attended,
        "lectures_missed": total - attended,
        "attendance_percentage": _percentage(attended, total),
        "class_missing": not (student.student_class or student.section),
    }
# =========================
# HOME
# =========================
def home(request):
    return render(request, "home.html")
# =========================
# STUDENT LOGIN
# =========================
def student_login(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None and Student.objects.filter(user=user).exists():
            login(request, user)
            return redirect("student_dashboard")
        return render(request, "student_login.html", {"error": "Invalid student username or password."})
    return render(request, "student_login.html")
# =========================
# STUDENT FORGOT PASSWORD
# =========================
def student_forgot_password(request):
    if request.method == "POST":
        student_id = request.POST.get("student_id", "").strip()
        new_password = request.POST.get("new_password", "")
        try:
            student = Student.objects.get(student_id=student_id)
            user = student.user
            user.set_password(new_password)
            user.save()
            return redirect("student_login")
        except Student.DoesNotExist:
            return render(request, "student_forgot_password.html", {"error": "Student ID not found."})
    return render(request, "student_forgot_password.html")
# =========================
# TEACHER FORGOT PASSWORD
# =========================
def teacher_forgot_password(request):
    if request.method == "POST":
        teacher_id = request.POST.get("teacher_id", "").strip()
        new_password = request.POST.get("new_password", "")
        try:
            teacher = Teacher.objects.get(teacher_id=teacher_id)
            user = teacher.user
            user.set_password(new_password)
            user.save()
            return redirect("teacher_login")
        except Teacher.DoesNotExist:
            return render(request, "teacher_forgot_password.html", {"error": "Teacher ID not found."})
    return render(request, "teacher_forgot_password.html")
# =========================
# STUDENT REGISTER
# =========================
def student_register(request):
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip()
        username = request.POST.get("username", "").strip()
        student_id = request.POST.get("student_id", "").strip()
        password = request.POST.get("password", "")
        student_class = _clean_class(request.POST.get("student_class", ""))
        section = _clean_section(request.POST.get("section", ""))
        name_parts = full_name.split()
        first_name = name_parts[0] if name_parts else ""
        last_name = " ".join(name_parts[1:])
        classes, sections = _class_section_options()
        def register_error(message):
            return render(request, "student_register.html", {
                "error": message,
                "form": {
                    "full_name": full_name,
                    "email": email,
                    "username": username,
                    "student_id": student_id,
                    "student_class": student_class,
                    "section": section,
                },
                "class_options": classes,
                "section_options": sections,
            })
        if not all([full_name, email, username, student_id, password, student_class, section]):
            return register_error("Please fill in all fields, including Class and Section.")
        if User.objects.filter(username=username).exists():
            return register_error("Username already exists.")
        if User.objects.filter(email=email).exists():
            return register_error("Email already registered.")
        if Student.objects.filter(student_id=student_id).exists():
            return register_error("Roll No. already exists.")
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        Student.objects.create(
            user=user,
            student_id=student_id,
            student_class=student_class,
            section=section
        )
        login(request, user)
        return redirect("student_dashboard")
    classes, sections = _class_section_options()
    return render(request, "student_register.html", {
        "class_options": classes,
        "section_options": sections,
    })
# =========================
# STUDENT LOGOUT
# =========================
def student_logout(request):
    logout(request)
    return redirect("home")
# =========================
# STUDENT DASHBOARD
# =========================
@login_required
def student_dashboard(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    attendance_data = _student_attendance_data(student)
    total_quizzes = Quiz.objects.filter(active=True).count()
    quizzes_attempted = QuizAttempt.objects.filter(student=student).values("quiz").distinct().count()
    if total_quizzes > 0:
        quiz_participation = round((quizzes_attempted / total_quizzes) * 100)
    else:
        quiz_participation = 0
    return render(request, "student_dashboard.html", {
        "attendance_percentage": attendance_data["attendance_percentage"],
        "lectures_attended": attendance_data["lectures_attended"],
        "total_lectures": attendance_data["total_lectures"],
        "lectures_missed": attendance_data["lectures_missed"],
        "quiz_participation": quiz_participation,
    })
# =========================
# ATTENDANCE
# =========================
@login_required
def attendance(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    # Only THIS student's data: sessions of their class/section + their own records
    data = _student_attendance_data(student)
    return render(request, "attendance.html", {
        "records": data["rows"],
        "total_lectures": data["total_lectures"],
        "lectures_attended": data["lectures_attended"],
        "lectures_missed": data["lectures_missed"],
        "attendance_percentage": data["attendance_percentage"],
        "class_missing": data["class_missing"],
    })
# =========================
# TEACHER LOGIN
# =========================
def teacher_login(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user is not None and Teacher.objects.filter(user=user).exists():
            login(request, user)
            return redirect("teacher_dashboard")
        return render(request, "teacher_login.html", {"error": "Invalid teacher username or password."})
    return render(request, "teacher_login.html")
# =========================
# TEACHER REGISTER
# =========================
def teacher_register(request):
    if request.method == "POST":
        full_name = request.POST.get("teacher_name", "").strip()
        email = request.POST.get("email", "").strip()
        username = request.POST.get("username", "").strip()
        teacher_id = request.POST.get("teacher_id", "").strip()
        password = request.POST.get("password", "")
        name_parts = full_name.split()
        first_name = name_parts[0] if name_parts else ""
        last_name = " ".join(name_parts[1:])
        if User.objects.filter(username=username).exists():
            return render(request, "teacher_register.html", {"error": "Username already exists."})
        if User.objects.filter(email=email).exists():
            return render(request, "teacher_register.html", {"error": "Email already registered."})
        if Teacher.objects.filter(teacher_id=teacher_id).exists():
            return render(request, "teacher_register.html", {"error": "Teacher ID already exists."})
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        Teacher.objects.create(user=user, teacher_id=teacher_id)
        login(request, user)
        return redirect("teacher_dashboard")
    return render(request, "teacher_register.html")
# =========================
# TEACHER DASHBOARD
# =========================
@login_required
def teacher_dashboard(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    return render(request, "teacher_dashboard.html")
# =========================
# TEACHER LOGOUT
# =========================
def teacher_logout(request):
    logout(request)
    return redirect("home")
# =========================
# CREATE QUIZ
# =========================
@login_required
def create_quiz(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        subject = request.POST.get("subject", "").strip()
        quiz_type = request.POST.get("quiz_type", "revision")
        if not title or not subject:
            return render(request, "create_quiz.html", {"error": "Please enter quiz title and subject."})
        if quiz_type not in ["revision", "engagement"]:
            return render(request, "create_quiz.html", {"error": "Invalid quiz type."})
        quiz = Quiz.objects.create(
            title=title,
            subject=subject,
            teacher=teacher,
            quiz_type=quiz_type,
            attendance_session=None,
            active=False
        )
        return redirect("add_question", quiz_id=quiz.id)
    return render(request, "create_quiz.html")
# =========================
# ADD QUESTION
# =========================
@login_required
def add_question(request, quiz_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    quiz = Quiz.objects.get(id=quiz_id)
    teacher = Teacher.objects.get(user=request.user)
    if quiz.teacher != teacher:
        return redirect("manage_quizzes")
    if request.method == "POST":
        question_text = request.POST.get("question_text")
        option_a = request.POST.get("option_a")
        option_b = request.POST.get("option_b")
        option_c = request.POST.get("option_c")
        option_d = request.POST.get("option_d")
        correct_option = request.POST.get("correct_option")
        Question.objects.create(
            quiz=quiz,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option
        )
        return render(request, "add_question.html", {
            "quiz": quiz,
            "success": "Question added successfully!"
        })
    return render(request, "add_question.html", {"quiz": quiz})
# =========================
# MANAGE QUIZZES
# =========================
@login_required
def manage_quizzes(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    quizzes = Quiz.objects.filter(teacher=teacher).order_by("-created_at")
    return render(request, "manage_quizzes.html", {"quizzes": quizzes})
# =========================
# MANAGE QUESTIONS
# =========================
@login_required
def manage_questions(request, quiz_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    quiz = Quiz.objects.get(id=quiz_id)
    if quiz.teacher != teacher:
        return redirect("manage_quizzes")
    questions = Question.objects.filter(quiz=quiz)
    return render(request, "manage_questions.html", {
        "quiz": quiz,
        "questions": questions
    })
# =========================
# EDIT QUESTION
# =========================
@login_required
def edit_question(request, question_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    question = Question.objects.get(id=question_id)
    if question.quiz.teacher != teacher:
        return redirect("manage_quizzes")
    if request.method == "POST":
        question.question_text = request.POST.get("question_text")
        question.option_a = request.POST.get("option_a")
        question.option_b = request.POST.get("option_b")
        question.option_c = request.POST.get("option_c")
        question.option_d = request.POST.get("option_d")
        question.correct_option = request.POST.get("correct_option")
        question.save()
        return redirect("manage_quizzes")
    return render(request, "edit_question.html", {"question": question})
# =========================
# DELETE QUESTION
# =========================
@login_required
def delete_question(request, question_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    question = Question.objects.get(id=question_id)
    if question.quiz.teacher != teacher:
        return redirect("manage_quizzes")
    if request.method == "POST":
        question.delete()
    return redirect("manage_quizzes")
# =========================
# STUDENT QUIZZES
# =========================
@login_required
def student_quizzes(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    expiry_time = timezone.now() - timedelta(hours=1)
    quizzes = Quiz.objects.filter(active=True, created_at__gte=expiry_time).order_by("-created_at")
    attempted_quizzes = QuizAttempt.objects.filter(student=student).values_list("quiz_id", flat=True)
    return render(request, "student_quizzes.html", {
        "quizzes": quizzes,
        "attempted_quizzes": attempted_quizzes
    })
# =========================
# QUIZ HISTORY
# =========================
@login_required
def quiz_history(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    quiz_attempts = QuizAttempt.objects.filter(student=student).select_related("quiz").order_by("-submitted_at")
    return render(request, "quiz_history.html", {"quiz_attempts": quiz_attempts})
# =========================
# STUDENT ENGAGEMENT
# =========================
@login_required
def student_engagement(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    attempts = QuizAttempt.objects.filter(
        student=student,
        quiz__quiz_type="engagement"
    ).select_related("quiz").order_by("-submitted_at")
    total_attempts = attempts.count()
    total_score = sum(attempt.score for attempt in attempts)
    total_questions = sum(attempt.total_questions for attempt in attempts)
    if total_questions > 0:
        average_score = round((total_score / total_questions) * 100)
    else:
        average_score = 0
    return render(request, "student_engagement.html", {
        "attempts": attempts,
        "total_attempts": total_attempts,
        "average_score": average_score,
    })
# =========================
# ATTEMPT QUIZ
# =========================

@login_required
def attempt_quiz(request, quiz_id):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    try:
        quiz = Quiz.objects.get(id=quiz_id, active=True)
    except Quiz.DoesNotExist:
        return redirect("student_dashboard")
    session = quiz.attendance_session
    if quiz.quiz_type in ["revision", "engagement"]:
        if not session or not session.active:
            return render(request, "attempt_quiz.html", {
                "quiz": quiz,
                "questions": Question.objects.filter(quiz=quiz),
                "blocked": True,
                "error": "This quiz is not connected to an active lecture."
            })
    if session and not _student_in_session(student, session):
        return render(request, "attempt_quiz.html", {
            "quiz": quiz,
            "questions": Question.objects.filter(quiz=quiz),
            "blocked": True,
            "error": (
                "This lecture is for Class %s, Section %s. Your profile shows "
                "Class %s, Section %s. If your details are wrong, update them "
                "using Edit Details on your dashboard."
            ) % (
                session.student_class or "-",
                session.section or "-",
                student.student_class or "-",
                student.section or "-",
            )
        })
    revision_quiz = None
    if session:
        revision_quiz = Quiz.objects.filter(
            attendance_session=session,
            quiz_type="revision",
            active=True
        ).first()
    if quiz.quiz_type == "engagement":
        if not revision_quiz or not QuizAttempt.objects.filter(
            student=student,
            quiz=revision_quiz
        ).exists():
            return render(request, "attempt_quiz.html", {
                "quiz": quiz,
                "questions": Question.objects.filter(quiz=quiz),
                "blocked": True,
                "error": "Please complete and submit the Revision Quiz first."
            })
    questions = Question.objects.filter(quiz=quiz)
    previous_attempt = QuizAttempt.objects.filter(
        student=student,
        quiz=quiz
    ).first()
    if previous_attempt:
        if quiz.quiz_type == "engagement" and revision_quiz:
            revision_submitted = QuizAttempt.objects.filter(
                student=student,
                quiz=revision_quiz
            ).exists()
            if revision_submitted and session.active:
                _mark_present(student, session)
        return render(request, "attempt_quiz.html", {
            "quiz": quiz,
            "questions": questions,
            "score": previous_attempt.score,
            "total_questions": previous_attempt.total_questions,
            "submitted": True
        })
    if request.method == "POST":
        total_questions = questions.count()
        if total_questions == 0:
            return render(request, "attempt_quiz.html", {
                "quiz": quiz,
                "questions": questions,
                "error": "This quiz has no questions."
            })
        score = 0
        question_data = []
        for question in questions:
            selected_answer = request.POST.get(
                f"question_{question.id}", ""
            ).upper()
            if selected_answer not in ["A", "B", "C", "D"]:
                return render(request, "attempt_quiz.html", {
                    "quiz": quiz,
                    "questions": questions,
                    "error": "Please answer all questions before submitting."
                })
            correct_answer = question.correct_option.upper()
            if selected_answer == correct_answer:
                score += 1
            question_data.append({
                "question": question.question_text,
                "option_a": question.option_a,
                "option_b": question.option_b,
                "option_c": question.option_c,
                "option_d": question.option_d,
                "selected_answer": selected_answer,
                "correct_answer": correct_answer
            })
        with transaction.atomic():
            QuizAttempt.objects.create(
                student=student,
                quiz=quiz,
                score=score,
                total_questions=total_questions,
                question_data=question_data
            )
            if quiz.quiz_type == "engagement" and revision_quiz:
                both_submitted = QuizAttempt.objects.filter(
                    student=student,
                    quiz=revision_quiz
                ).exists()
                if both_submitted and session.active:
                    _mark_present(student, session)
        return render(request, "attempt_quiz.html", {
            "quiz": quiz,
            "questions": questions,
            "score": score,
            "total_questions": total_questions,
            "submitted": True
        })
    return render(request, "attempt_quiz.html", {
        "quiz": quiz,
        "questions": questions
    })

# =========================
# TEACHER QUIZ RESULTS
# =========================
@login_required
def teacher_quiz_results(request, quiz_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    quiz = Quiz.objects.get(id=quiz_id)
    if quiz.teacher != teacher:
        return redirect("manage_quizzes")
    attempts = QuizAttempt.objects.filter(quiz=quiz).select_related("student").order_by("-submitted_at")
    return render(request, "teacher_quiz_results.html", {
        "quiz": quiz,
        "attempts": attempts
    })
# =========================
# PUBLISH QUIZ
# =========================

@login_required
def publish_quiz(request, quiz_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    try:
        quiz = Quiz.objects.get(id=quiz_id, teacher=teacher)
    except Quiz.DoesNotExist:
        return redirect("manage_quizzes")
    if quiz.quiz_type != "engagement":
        return redirect("manage_quizzes")
    if quiz.active:
        return redirect("manage_quizzes")
    sessions = AttendanceSession.objects.filter(
        teacher=teacher,
        active=True,
        subject=quiz.subject
    ).order_by("-created_at")
    if request.method == "POST":
        attendance_session_id = request.POST.get("attendance_session")
        if not attendance_session_id:
            return render(request, "publish_quiz.html", {
                "quiz": quiz,
                "sessions": sessions,
                "error": "Please select an attendance session."
            })
        try:
            attendance_session = AttendanceSession.objects.get(
                id=attendance_session_id,
                teacher=teacher,
                active=True,
                subject=quiz.subject
            )
        except AttendanceSession.DoesNotExist:
            return render(request, "publish_quiz.html", {
                "quiz": quiz,
                "sessions": sessions,
                "error": "Selected attendance session is invalid."
            })
        if not Question.objects.filter(quiz=quiz).exists():
            return render(request, "publish_quiz.html", {
                "quiz": quiz,
                "sessions": sessions,
                "error": "Please add questions before giving this quiz to students."
            })
        quiz.attendance_session = attendance_session
        quiz.active = True
        quiz.save()
        return redirect("manage_quizzes")
    return render(request, "publish_quiz.html", {
        "quiz": quiz,
        "sessions": sessions
    })

# =========================
# TEACHER ENGAGEMENT
# =========================
@login_required
def teacher_engagement(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    quizzes = Quiz.objects.filter(teacher=teacher).order_by("-created_at")
    attempts = QuizAttempt.objects.filter(
        quiz__teacher=teacher
    ).select_related("student", "quiz").order_by("-submitted_at")
    total_quizzes = quizzes.count()
    total_attempts = attempts.count()
    total_students = Student.objects.filter(
        quizattempt__quiz__teacher=teacher
    ).distinct().count() if hasattr(Student, "quizattempt") else 0
    return render(request, "teacher_engagement.html", {
        "quizzes": quizzes,
        "attempts": attempts,
        "total_quizzes": total_quizzes,
        "total_attempts": total_attempts,
        "total_students": total_students,
    })
# =========================
# CREATE ATTENDANCE SESSION
# =========================

@login_required
def create_attendance_session(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    classes, sections = _class_section_options()
    def session_form(error=None, form=None):
        return render(request, "create_attendance_session.html", {
            "error": error,
            "form": form or {},
            "class_options": classes,
            "section_options": sections,
        })
    if request.method == "POST":
        student_class = _clean_class(request.POST.get("student_class", ""))
        section = _clean_section(request.POST.get("section", ""))
        subject = request.POST.get("subject", "").strip()
        form = {
            "student_class": student_class,
            "section": section,
            "subject": subject,
        }
        if not student_class or not section or not subject:
            return session_form("Please enter Class, Section and Subject.", form)
        revision_quiz = Quiz.objects.filter(
            teacher=teacher,
            subject=subject,
            quiz_type="revision",
            active=False
        ).order_by("-created_at").first()
        if not revision_quiz:
            return session_form(
                "Please create a Revision Quiz with questions for this subject "
                "before creating the attendance session.",
                form
            )
        if not Question.objects.filter(quiz=revision_quiz).exists():
            return session_form(
                "Your Revision Quiz for this subject has no questions yet. "
                "Please add questions first.",
                form
            )
        with transaction.atomic():
            session = AttendanceSession.objects.create(
                subject=subject,
                student_class=student_class,
                section=section,
                teacher=teacher,
                session_code=str(uuid.uuid4()),
                date=timezone.localdate()
            )
            revision_quiz.attendance_session = session
            revision_quiz.active = True
            revision_quiz.save()
        return redirect("attendance_qr", session_id=session.id)
    return session_form()

# =========================
# SHOW ATTENDANCE QR CODE
# =========================
@login_required
def attendance_qr(request, session_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    try:
        session = AttendanceSession.objects.get(id=session_id)
    except AttendanceSession.DoesNotExist:
        return redirect("teacher_dashboard")
    if session.teacher != teacher:
        return redirect("teacher_dashboard")
    # The QR image itself is produced by attendance_qr_image (one per session)
    return render(request, "attendance_qr.html", {"session": session})
# =========================
# QR CODE IMAGE (one unique image per session)
# =========================
@login_required
def attendance_qr_image(request, session_id):
    if not Teacher.objects.filter(user=request.user).exists():
        raise Http404
    session = AttendanceSession.objects.filter(
        id=session_id,
        teacher__user=request.user
    ).first()
    if session is None:
        raise Http404
    # Build QR URL from the current browser host
    attendance_url = request.build_absolute_uri(
        reverse("scan_attendance", args=[session.id])
    )
    buffer = BytesIO()
    qrcode.make(attendance_url).save(buffer)
    return HttpResponse(buffer.getvalue(), content_type="image/png")
# =========================
# TEACHER: DAILY ATTENDANCE REGISTER
# =========================
@login_required
def attendance_register(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    error = None
    selected_date = timezone.localdate()
    raw_date = request.GET.get("date", "").strip()
    if raw_date:
        try:
            selected_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            error = "Invalid date. Showing today's sessions instead."
    # Only THIS teacher's sessions
    sessions = AttendanceSession.objects.filter(
        teacher=teacher,
        date=selected_date
    ).order_by("created_at", "id")
    session_rows = []
    for session in sessions:
        register = _build_session_register(session)
        session_rows.append({
            "session": session,
            "total": register["total"],
            "present": register["present"],
            "absent": register["absent"],
            "percentage": register["percentage"],
        })
    recent_dates = list(
        AttendanceSession.objects.filter(teacher=teacher)
        .values_list("date", flat=True)
        .distinct()
        .order_by("-date")[:15]
    )
    return render(request, "attendance_register.html", {
        "selected_date": selected_date,
        "session_rows": session_rows,
        "recent_dates": recent_dates,
        "error": error,
    })
# =========================
# TEACHER: REGISTER OF ONE SESSION
# =========================
@login_required
def attendance_register_session(request, session_id):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    # A teacher can never open another teacher's session
    session = AttendanceSession.objects.filter(
        id=session_id,
        teacher=teacher
    ).first()
    if session is None:
        return redirect("attendance_register")
    register = _build_session_register(session)
    return render(request, "attendance_register_session.html", {
        "session": session,
        "rows": register["rows"],
        "total_students": register["total"],
        "present_students": register["present"],
        "absent_students": register["absent"],
        "attendance_percentage": register["percentage"],
    })

# =========================
# SCAN ATTENDANCE
# =========================

@login_required(login_url="/student-login/")
def scan_attendance(request, session_id):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    try:
        session = AttendanceSession.objects.get(
            id=session_id,
            active=True
        )
    except AttendanceSession.DoesNotExist:
        return render(request, "attendance_success.html", {
            "failed": True,
            "message": "This attendance session is invalid or inactive."
        })
    revision_quiz = Quiz.objects.filter(
        attendance_session=session,
        quiz_type="revision",
        active=True
    ).first()
    if not revision_quiz:
        return render(request, "attendance_success.html", {
            "failed": True,
            "message": "Revision Quiz is not available for this lecture. Attendance has not been marked."
        })
    if not Question.objects.filter(quiz=revision_quiz).exists():
        return render(request, "attendance_success.html", {
            "failed": True,
            "message": "Revision Quiz has no questions. Attendance has not been marked."
        })
    student = Student.objects.get(user=request.user)
    if not _student_in_session(student, session):
        return render(request, "attendance_success.html", {
            "failed": True,
            "message": (
                "This lecture is for Class %s, Section %s, but your profile shows "
                "Class %s, Section %s. Attendance has not been marked. If your "
                "details are wrong, update them using Edit Details."
            ) % (
                session.student_class or "-",
                session.section or "-",
                student.student_class or "-",
                student.section or "-",
            )
        })
    # Scanning alone never marks attendance: the student must now complete
    # the Revision Quiz and then the Engagement Quiz.
    return redirect("attempt_quiz", quiz_id=revision_quiz.id)
# =========================
# EDIT STUDENT DETAILS
# =========================
@login_required
def edit_student_details(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    student = Student.objects.get(user=request.user)
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip()
        student_id = request.POST.get("student_id", "").strip()
        student_class = _clean_class(request.POST.get("student_class", ""))
        section = _clean_section(request.POST.get("section", ""))
        classes, sections = _class_section_options()
        def edit_error(message):
            return render(request, "edit_student_details.html", {
                "error": message,
                "class_options": classes,
                "section_options": sections,
            })
        if not full_name or not email or not student_id or not student_class or not section:
            return edit_error("Please fill in all fields, including Class and Section.")
        if User.objects.filter(email=email).exclude(id=request.user.id).exists():
            return edit_error("This email is already registered with another account.")
        if Student.objects.filter(student_id=student_id).exclude(id=student.id).exists():
            return edit_error("This Roll No. is already registered with another student.")
        name_parts = full_name.split()
        if len(name_parts) == 0:
            request.user.first_name = ""
            request.user.last_name = ""
        elif len(name_parts) == 1:
            request.user.first_name = name_parts[0]
            request.user.last_name = ""
        else:
            request.user.first_name = name_parts[0]
            request.user.last_name = " ".join(name_parts[1:])
        request.user.email = email
        request.user.save()
        student.student_id = student_id
        student.student_class = student_class
        student.section = section
        student.save()
        return redirect("student_dashboard")
    classes, sections = _class_section_options()
    return render(request, "edit_student_details.html", {
        "class_options": classes,
        "section_options": sections,
    })
# =========================
# EDIT TEACHER DETAILS
# =========================
@login_required
def edit_teacher_details(request):
    if not Teacher.objects.filter(user=request.user).exists():
        return redirect("home")
    teacher = Teacher.objects.get(user=request.user)
    if request.method == "POST":
        full_name = request.POST.get("teacher_name", "").strip()
        email = request.POST.get("email", "").strip()
        teacher_id = request.POST.get("teacher_id", "").strip()
        if Teacher.objects.filter(teacher_id=teacher_id).exclude(id=teacher.id).exists():
            return render(request, "edit_teacher_details.html", {
                "teacher": teacher,
                "error": "This Teacher ID is already registered with another teacher."
            })
        name_parts = full_name.split()
        if len(name_parts) == 0:
            request.user.first_name = ""
            request.user.last_name = ""
        elif len(name_parts) == 1:
            request.user.first_name = name_parts[0]
            request.user.last_name = ""
        else:
            request.user.first_name = name_parts[0]
            request.user.last_name = " ".join(name_parts[1:])
        request.user.email = email
        request.user.save()
        teacher.teacher_id = teacher_id
        teacher.save()
        return redirect("teacher_dashboard")
    return render(request, "edit_teacher_details.html", {"teacher": teacher})
# =========================
# STUDENT QR SCANNER PAGE
# =========================
@login_required(login_url="/student-login/")
def scan_qr(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    return render(request, "scan_qr.html")
