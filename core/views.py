# NOTE: This file is NOT used by the project. All URLs are wired to
# classplus/views.py. It is kept only so nothing is deleted; do not edit it.
from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.utils import timezone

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
# HOME
# =========================

def home(request):
    return render(request, "home.html")


# =========================
# STUDENT LOGIN
# =========================

def student_login(request):

    if request.method == "POST":

        username = request.POST.get(
            "username",
            ""
        ).strip()

        password = request.POST.get(
            "password",
            ""
        )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and Student.objects.filter(
            user=user
        ).exists():

            login(request, user)

            return redirect(
                "student_dashboard"
            )

        return render(
            request,
            "student_login.html",
            {
                "error": "Invalid student username or password."
            }
        )

    return render(
        request,
        "student_login.html"
    )


# =========================
# STUDENT FORGOT PASSWORD
# =========================

def student_forgot_password(request):

    if request.method == "POST":

        student_id = request.POST.get(
            "student_id",
            ""
        ).strip()

        new_password = request.POST.get(
            "new_password",
            ""
        )

        try:

            student = Student.objects.get(
                student_id=student_id
            )

            user = student.user

            user.set_password(new_password)
            user.save()

            return redirect(
                "student_login"
            )

        except Student.DoesNotExist:

            return render(
                request,
                "student_forgot_password.html",
                {
                    "error": "Student ID not found."
                }
            )

    return render(
        request,
        "student_forgot_password.html"
    )


# =========================
# TEACHER FORGOT PASSWORD
# =========================

def teacher_forgot_password(request):

    if request.method == "POST":

        teacher_id = request.POST.get(
            "teacher_id",
            ""
        ).strip()

        new_password = request.POST.get(
            "new_password",
            ""
        )

        try:

            teacher = Teacher.objects.get(
                teacher_id=teacher_id
            )

            user = teacher.user

            user.set_password(new_password)
            user.save()

            return redirect(
                "teacher_login"
            )

        except Teacher.DoesNotExist:

            return render(
                request,
                "teacher_forgot_password.html",
                {
                    "error": "Teacher ID not found."
                }
            )

    return render(
        request,
        "teacher_forgot_password.html"
    )


# =========================
# STUDENT REGISTER
# =========================

def student_register(request):

    if request.method == "POST":

        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        email = request.POST.get(
            "email",
            ""
        ).strip()

        username = request.POST.get(
            "username",
            ""
        ).strip()

        student_id = request.POST.get(
            "student_id",
            ""
        ).strip()

        password = request.POST.get(
            "password",
            ""
        )

        name_parts = full_name.split()

        first_name = (
            name_parts[0]
            if name_parts
            else ""
        )

        last_name = (
            " ".join(name_parts[1:])
        )

        if User.objects.filter(
            username=username
        ).exists():

            return render(
                request,
                "student_register.html",
                {
                    "error": "Username already exists."
                }
            )

        if User.objects.filter(
            email=email
        ).exists():

            return render(
                request,
                "student_register.html",
                {
                    "error": "Email already registered."
                }
            )

        if Student.objects.filter(
            student_id=student_id
        ).exists():

            return render(
                request,
                "student_register.html",
                {
                    "error": "Roll No. already exists."
                }
            )

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )

        Student.objects.create(
            user=user,
            student_id=student_id
        )

        login(
            request,
            user
        )

        return redirect(
            "student_dashboard"
        )

    return render(
        request,
        "student_register.html"
    )


# =========================
# STUDENT LOGOUT
# =========================

def student_logout(request):

    logout(request)

    return redirect(
        "home"
    )


# =========================
# STUDENT DASHBOARD
# =========================

@login_required
def student_dashboard(request):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    total_lectures = Attendance.objects.filter(
        student=student
    ).count()

    lectures_attended = Attendance.objects.filter(
        student=student,
        status=True
    ).count()

    if total_lectures > 0:

        attendance_percentage = round(
            (lectures_attended / total_lectures) * 100
        )

    else:

        attendance_percentage = 0

    total_quizzes = Quiz.objects.filter(
        active=True
    ).count()

    quizzes_attempted = QuizAttempt.objects.filter(
        student=student
    ).values(
        "quiz"
    ).distinct().count()

    if total_quizzes > 0:

        quiz_participation = round(
            (quizzes_attempted / total_quizzes) * 100
        )

    else:

        quiz_participation = 0

    return render(
        request,
        "student_dashboard.html",
        {
            "attendance_percentage": attendance_percentage,
            "lectures_attended": lectures_attended,
            "quiz_participation": quiz_participation,
        }
    )


# =========================
# ATTENDANCE
# =========================

@login_required
def attendance(request):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    records = Attendance.objects.filter(
        student=student
    ).order_by(
        "-date"
    )

    return render(
        request,
        "attendance.html",
        {
            "records": records
        }
    )


# =========================
# TEACHER LOGIN
# =========================

def teacher_login(request):

    if request.method == "POST":

        username = request.POST.get(
            "username"
        )

        password = request.POST.get(
            "password"
        )

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None and Teacher.objects.filter(
            user=user
        ).exists():

            login(
                request,
                user
            )

            return redirect(
                "teacher_dashboard"
            )

        return render(
            request,
            "teacher_login.html",
            {
                "error": "Invalid teacher username or password."
            }
        )

    return render(
        request,
        "teacher_login.html"
    )


# =========================
# TEACHER REGISTER
# =========================

def teacher_register(request):

    if request.method == "POST":

        full_name = request.POST.get(
            "teacher_name",
            ""
        ).strip()

        email = request.POST.get(
            "email",
            ""
        ).strip()

        username = request.POST.get(
            "username",
            ""
        ).strip()

        teacher_id = request.POST.get(
            "teacher_id",
            ""
        ).strip()

        password = request.POST.get(
            "password",
            ""
        )

        name_parts = full_name.split()

        first_name = (
            name_parts[0]
            if name_parts
            else ""
        )

        last_name = (
            " ".join(name_parts[1:])
        )

        if User.objects.filter(
            username=username
        ).exists():

            return render(
                request,
                "teacher_register.html",
                {
                    "error": "Username already exists."
                }
            )

        if User.objects.filter(
            email=email
        ).exists():

            return render(
                request,
                "teacher_register.html",
                {
                    "error": "Email already registered."
                }
            )

        if Teacher.objects.filter(
            teacher_id=teacher_id
        ).exists():

            return render(
                request,
                "teacher_register.html",
                {
                    "error": "Teacher ID already exists."
                }
            )

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )

        Teacher.objects.create(
            user=user,
            teacher_id=teacher_id
        )

        login(
            request,
            user
        )

        return redirect(
            "teacher_dashboard"
        )

    return render(
        request,
        "teacher_register.html"
    )


# =========================
# TEACHER DASHBOARD
# =========================

@login_required
def teacher_dashboard(request):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    return render(
        request,
        "teacher_dashboard.html"
    )


# =========================
# TEACHER LOGOUT
# =========================

def teacher_logout(request):

    logout(request)

    return redirect(
        "home"
    )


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
            return render(
                request,
                "create_quiz.html",
                {
                    "error": "Please enter quiz title and subject."
                }
            )

        if quiz_type not in ["revision", "engagement"]:
            return render(
                request,
                "create_quiz.html",
                {
                    "error": "Invalid quiz type."
                }
            )

        quiz = Quiz.objects.create(
            title=title,
            subject=subject,
            teacher=teacher,
            quiz_type=quiz_type,
            attendance_session=None,
            active=False
        )

        return redirect(
            "add_question",
            quiz_id=quiz.id
        )

    return render(request, "create_quiz.html")



# =========================
# ADD QUESTION
# =========================

@login_required
def add_question(request, quiz_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    quiz = Quiz.objects.get(
        id=quiz_id
    )

    teacher = Teacher.objects.get(
        user=request.user
    )

    if quiz.teacher != teacher:

        return redirect(
            "manage_quizzes"
        )

    if request.method == "POST":

        question_text = request.POST.get(
            "question_text"
        )

        option_a = request.POST.get(
            "option_a"
        )

        option_b = request.POST.get(
            "option_b"
        )

        option_c = request.POST.get(
            "option_c"
        )

        option_d = request.POST.get(
            "option_d"
        )

        correct_option = request.POST.get(
            "correct_option"
        )

        Question.objects.create(
            quiz=quiz,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_option=correct_option
        )

        return render(
            request,
            "add_question.html",
            {
                "quiz": quiz,
                "success": "Question added successfully!"
            }
        )

    return render(
        request,
        "add_question.html",
        {
            "quiz": quiz
        }
    )


# =========================
# MANAGE QUIZZES
# =========================

@login_required
def manage_quizzes(request):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    quizzes = Quiz.objects.filter(
        teacher=teacher
    ).order_by(
        "-created_at"
    )

    return render(
        request,
        "manage_quizzes.html",
        {
            "quizzes": quizzes
        }
    )


# =========================
# MANAGE QUESTIONS
# =========================

@login_required
def manage_questions(request, quiz_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    quiz = Quiz.objects.get(
        id=quiz_id
    )

    if quiz.teacher != teacher:

        return redirect(
            "manage_quizzes"
        )

    questions = Question.objects.filter(
        quiz=quiz
    )

    return render(
        request,
        "manage_questions.html",
        {
            "quiz": quiz,
            "questions": questions
        }
    )


# =========================
# EDIT QUESTION
# =========================

@login_required
def edit_question(request, question_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    question = Question.objects.get(
        id=question_id
    )

    if question.quiz.teacher != teacher:

        return redirect(
            "manage_quizzes"
        )

    if request.method == "POST":

        question.question_text = request.POST.get(
            "question_text"
        )

        question.option_a = request.POST.get(
            "option_a"
        )

        question.option_b = request.POST.get(
            "option_b"
        )

        question.option_c = request.POST.get(
            "option_c"
        )

        question.option_d = request.POST.get(
            "option_d"
        )

        question.correct_option = request.POST.get(
            "correct_option"
        )

        question.save()

        return redirect(
            "manage_quizzes"
        )

    return render(
        request,
        "edit_question.html",
        {
            "question": question
        }
    )


# =========================
# DELETE QUESTION
# =========================

@login_required
def delete_question(request, question_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    question = Question.objects.get(
        id=question_id
    )

    if question.quiz.teacher != teacher:

        return redirect(
            "manage_quizzes"
        )

    if request.method == "POST":

        question.delete()

    return redirect(
        "manage_quizzes"
    )


# =========================
# STUDENT QUIZZES
# =========================

@login_required
def student_quizzes(request):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    expiry_time = timezone.now() - timedelta(
        hours=1
    )

    quizzes = Quiz.objects.filter(
        active=True,
        created_at__gte=expiry_time
    ).order_by(
        "-created_at"
    )

    attempted_quizzes = QuizAttempt.objects.filter(
        student=student
    ).values_list(
        "quiz_id",
        flat=True
    )

    return render(
        request,
        "student_quizzes.html",
        {
            "quizzes": quizzes,
            "attempted_quizzes": attempted_quizzes
        }
    )


# =========================
# QUIZ HISTORY
# =========================

@login_required
def quiz_history(request):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    quiz_attempts = QuizAttempt.objects.filter(
        student=student
    ).select_related(
        "quiz"
    ).order_by(
        "-submitted_at"
    )

    return render(
        request,
        "quiz_history.html",
        {
            "quiz_attempts": quiz_attempts
        }
    )


# =========================
# STUDENT ENGAGEMENT
# =========================

@login_required
def student_engagement(request):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    # Only Engagement Quiz attempts
    attempts = QuizAttempt.objects.filter(
        student=student,
        quiz__quiz_type="engagement"
    ).select_related(
        "quiz"
    ).order_by(
        "-submitted_at"
    )

    total_attempts = attempts.count()

    total_score = sum(
        attempt.score
        for attempt in attempts
    )

    total_questions = sum(
        attempt.total_questions
        for attempt in attempts
    )

    if total_questions > 0:

        average_score = round(
            (total_score / total_questions) * 100
        )

    else:

        average_score = 0

    return render(
        request,
        "student_engagement.html",
        {
            "attempts": attempts,
            "total_attempts": total_attempts,
            "average_score": average_score,
        }
    )


# =========================
# ATTEMPT QUIZ
# =========================

@login_required
def attempt_quiz(request, quiz_id):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    quiz = Quiz.objects.get(
        id=quiz_id
    )

    questions = Question.objects.filter(
        quiz_id=quiz.id
    )

    student = Student.objects.get(
        user=request.user
    )

    previous_attempt = QuizAttempt.objects.filter(
        student=student,
        quiz=quiz
    ).first()

    if previous_attempt:

        return render(
            request,
            "attempt_quiz.html",
            {
                "quiz": quiz,
                "questions": questions,
                "score": previous_attempt.score,
                "total_questions": previous_attempt.total_questions,
                "submitted": True
            }
        )

    if request.method == "POST":

        score = 0

        total_questions = questions.count()

        question_data = []

        for question in questions:

            selected_answer = request.POST.get(
                f"question_{question.id}"
            )

            if selected_answer == question.correct_option:

                score += 1

            question_data.append({
                "question": question.question_text,
                "option_a": question.option_a,
                "option_b": question.option_b,
                "option_c": question.option_c,
                "option_d": question.option_d,
                "selected_answer": selected_answer,
                "correct_answer": question.correct_option
            })

        QuizAttempt.objects.create(
            student=student,
            quiz=quiz,
            score=score,
            total_questions=total_questions,
            question_data=question_data
        )

        return render(
            request,
            "attempt_quiz.html",
            {
                "quiz": quiz,
                "questions": questions,
                "score": score,
                "total_questions": total_questions,
                "submitted": True
            }
        )

    return render(
        request,
        "attempt_quiz.html",
        {
            "quiz": quiz,
            "questions": questions
        }
    )


# =========================
# TEACHER QUIZ RESULTS
# =========================

@login_required
def teacher_quiz_results(request, quiz_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    quiz = Quiz.objects.get(
        id=quiz_id
    )

    if quiz.teacher != teacher:

        return redirect(
            "manage_quizzes"
        )

    attempts = QuizAttempt.objects.filter(
        quiz=quiz
    ).select_related(
        "student"
    ).order_by(
        "-submitted_at"
    )

    return render(
        request,
        "teacher_quiz_results.html",
        {
            "quiz": quiz,
            "attempts": attempts
        }
    )


# =========================
# PUBLISH QUIZ
# =========================

@login_required
def publish_quiz(request, quiz_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    try:

        quiz = Quiz.objects.get(
            id=quiz_id,
            teacher=teacher
        )

    except Quiz.DoesNotExist:

        return redirect(
            "manage_quizzes"
        )

    if quiz.active:

        return redirect(
            "manage_quizzes"
        )

    sessions = AttendanceSession.objects.filter(
        teacher=teacher,
        active=True
    ).order_by(
        "-created_at"
    )

    if request.method == "POST":

        attendance_session_id = request.POST.get(
            "attendance_session"
        )

        if quiz.quiz_type == "engagement":

            if not attendance_session_id:

                return render(
                    request,
                    "publish_quiz.html",
                    {
                        "quiz": quiz,
                        "sessions": sessions,
                        "error": "Please select an attendance session."
                    }
                )

            try:

                attendance_session = AttendanceSession.objects.get(
                    id=attendance_session_id,
                    teacher=teacher,
                    active=True
                )

            except AttendanceSession.DoesNotExist:

                return render(
                    request,
                    "publish_quiz.html",
                    {
                        "quiz": quiz,
                        "sessions": sessions,
                        "error": "Selected attendance session is invalid."
                    }
                )

            quiz.attendance_session = attendance_session

        quiz.active = True

        quiz.save()

        return redirect(
            "manage_quizzes"
        )

    return render(
        request,
        "publish_quiz.html",
        {
            "quiz": quiz,
            "sessions": sessions
        }
    )


# =========================
# TEACHER ENGAGEMENT
# =========================

@login_required
def teacher_engagement(request):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    quizzes = Quiz.objects.filter(
        teacher=teacher
    ).order_by(
        "-created_at"
    )

    attempts = QuizAttempt.objects.filter(
        quiz__teacher=teacher
    ).select_related(
        "student",
        "quiz"
    ).order_by(
        "-submitted_at"
    )

    total_quizzes = quizzes.count()

    total_attempts = attempts.count()

    total_students = Student.objects.filter(
        quizattempt__quiz__teacher=teacher
    ).distinct().count() if hasattr(
        Student,
        "quizattempt"
    ) else 0

    return render(
        request,
        "teacher_engagement.html",
        {
            "quizzes": quizzes,
            "attempts": attempts,
            "total_quizzes": total_quizzes,
            "total_attempts": total_attempts,
            "total_students": total_students,
        }
    )


# =========================
# CREATE ATTENDANCE SESSION
# =========================

@login_required
def create_attendance_session(request):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    if request.method == "POST":

        subject = request.POST.get(
            "subject"
        )

        import uuid

        session_code = str(
            uuid.uuid4()
        )

        session = AttendanceSession.objects.create(
            subject=subject,
            teacher=teacher,
            session_code=session_code,
            date=timezone.now().date()
        )

        return redirect(
            "attendance_qr",
            session_id=session.id
        )

    return render(
        request,
        "create_attendance_session.html"
    )


# =========================
# SHOW ATTENDANCE QR CODE
# =========================

@login_required
def attendance_qr(request, session_id):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    session = AttendanceSession.objects.get(
        id=session_id
    )

    if session.teacher != teacher:

        return redirect(
            "teacher_dashboard"
        )

    qr = qrcode.make(
        f"http://10.132.72.44:8000/scan-attendance/{session.id}/"
    )

    qr_path = "core/static/attendance_qr.png"

    qr.save(
        qr_path
    )

    return render(
        request,
        "attendance_qr.html",
        {
            "session": session
        }
    )


# =========================
# SCAN ATTENDANCE
# =========================

@login_required(login_url="/student-login/")
def scan_attendance(request, session_id):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    session = AttendanceSession.objects.get(
        id=session_id
    )

    # Check if attendance is already marked
    existing = Attendance.objects.filter(
        student=student,
        subject=session.subject,
        date=session.date
    ).exists()

    if existing:

        return render(
            request,
            "attendance_success.html",
            {
                "message": "Attendance already marked for this session."
            }
        )

    # Find revision quiz for this attendance session
    revision_quiz = Quiz.objects.filter(
        attendance_session=session,
        quiz_type="revision",
        active=True
    ).first()

    # If revision quiz exists,
    # send student to quiz
    if revision_quiz:

        return redirect(
            "attempt_quiz",
            quiz_id=revision_quiz.id
        )

    # If no revision quiz exists,
    # mark attendance directly
    Attendance.objects.create(
        student=student,
        subject=session.subject,
        date=session.date
    )

    return render(
        request,
        "attendance_success.html",
        {
            "message": "Attendance marked successfully!"
        }
    )


# =========================
# EDIT STUDENT DETAILS
# =========================

@login_required
def edit_student_details(request):

    if not Student.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    student = Student.objects.get(
        user=request.user
    )

    if request.method == "POST":

        full_name = request.POST.get(
            "full_name",
            ""
        ).strip()

        email = request.POST.get(
            "email",
            ""
        ).strip()

        student_id = request.POST.get(
            "student_id",
            ""
        ).strip()

        if Student.objects.filter(
            student_id=student_id
        ).exclude(
            id=student.id
        ).exists():

            return render(
                request,
                "edit_student_details.html",
                {
                    "error": "This Roll No. is already registered with another student."
                }
            )

        name_parts = full_name.split()

        if len(name_parts) == 0:

            request.user.first_name = ""

            request.user.last_name = ""

        elif len(name_parts) == 1:

            request.user.first_name = name_parts[0]

            request.user.last_name = ""

        else:

            request.user.first_name = name_parts[0]

            request.user.last_name = (
                " ".join(name_parts[1:])
            )

        request.user.email = email

        request.user.save()

        student.student_id = student_id

        student.save()

        return redirect(
            "student_dashboard"
        )

    return render(
        request,
        "edit_student_details.html"
    )


# =========================
# EDIT TEACHER DETAILS
# =========================

@login_required
def edit_teacher_details(request):

    if not Teacher.objects.filter(
        user=request.user
    ).exists():

        return redirect(
            "home"
        )

    teacher = Teacher.objects.get(
        user=request.user
    )

    if request.method == "POST":

        full_name = request.POST.get(
            "teacher_name",
            ""
        ).strip()

        email = request.POST.get(
            "email",
            ""
        ).strip()

        teacher_id = request.POST.get(
            "teacher_id",
            ""
        ).strip()

        if Teacher.objects.filter(
            teacher_id=teacher_id
        ).exclude(
            id=teacher.id
        ).exists():

            return render(
                request,
                "edit_teacher_details.html",
                {
                    "teacher": teacher,
                    "error": "This Teacher ID is already registered with another teacher."
                }
            )

        name_parts = full_name.split()

        if len(name_parts) == 0:

            request.user.first_name = ""

            request.user.last_name = ""

        elif len(name_parts) == 1:

            request.user.first_name = name_parts[0]

            request.user.last_name = ""

        else:

            request.user.first_name = name_parts[0]

            request.user.last_name = (
                " ".join(name_parts[1:])
            )

        request.user.email = email

        request.user.save()

        teacher.teacher_id = teacher_id

        teacher.save()

        return redirect(
            "teacher_dashboard"
        )

    return render(
        request,
        "edit_teacher_details.html",
        {
            "teacher": teacher
        }
    )

# =========================
# STUDENT QR SCANNER PAGE
# =========================

@login_required(login_url="/student-login/")
def scan_qr(request):
    if not Student.objects.filter(user=request.user).exists():
        return redirect("home")
    return render(request, "scan_qr.html")
