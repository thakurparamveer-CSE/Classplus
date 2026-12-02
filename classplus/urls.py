from django.contrib import admin
from django.urls import path

from . import views


urlpatterns = [

    # =========================
    # ADMIN
    # =========================

    path(
        'admin/',
        admin.site.urls
    ),


    # =========================
    # HOME
    # =========================

    path(
        '',
        views.home,
        name='home'
    ),


    # =========================
    # STUDENT
    # =========================

    path(
        'student-login/',
        views.student_login,
        name='student_login'
    ),

    path(
        'student-register/',
        views.student_register,
        name='student_register'
    ),

    path(
        'student-dashboard/',
        views.student_dashboard,
        name='student_dashboard'
    ),

    path(
    'scan-qr/',
    views.scan_qr,
    name='scan_qr'
),

    path(
        'logout/',
        views.student_logout,
        name='logout'
    ),

    path(
        'attendance/',
        views.attendance,
        name='attendance'
    ),


    # =========================
    # STUDENT EDIT DETAILS
    # =========================

    path(
        'edit-student-details/',
        views.edit_student_details,
        name='edit_student_details'
    ),


    # =========================
    # STUDENT ENGAGEMENT
    # =========================

    path(
        'student-engagement/',
        views.student_engagement,
        name='student_engagement'
    ),


    # =========================
    # STUDENT FORGOT PASSWORD
    # =========================

    path(
        'student-forgot-password/',
        views.student_forgot_password,
        name='student_forgot_password'
    ),


    # =========================
    # STUDENT QUIZZES
    # =========================

    path(
        'student-quizzes/',
        views.student_quizzes,
        name='student_quizzes'
    ),

    path(
        'attempt-quiz/<int:quiz_id>/',
        views.attempt_quiz,
        name='attempt_quiz'
    ),

    path(
        'quiz-history/',
        views.quiz_history,
        name='quiz_history'
    ),


    # =========================
    # TEACHER
    # =========================

    path(
        'teacher-login/',
        views.teacher_login,
        name='teacher_login'
    ),

    path(
        'teacher-register/',
        views.teacher_register,
        name='teacher_register'
    ),

    path(
        'teacher-dashboard/',
        views.teacher_dashboard,
        name='teacher_dashboard'
    ),

    path(
        'teacher-logout/',
        views.teacher_logout,
        name='teacher_logout'
    ),


    # =========================
    # TEACHER EDIT DETAILS
    # =========================

    path(
        'edit-teacher-details/',
        views.edit_teacher_details,
        name='edit_teacher_details'
    ),


    # =========================
    # TEACHER ENGAGEMENT
    # =========================

    path(
        'teacher-engagement/',
        views.teacher_engagement,
        name='teacher_engagement'
    ),


    # =========================
    # TEACHER FORGOT PASSWORD
    # =========================

    path(
        'teacher-forgot-password/',
        views.teacher_forgot_password,
        name='teacher_forgot_password'
    ),


    # =========================
    # ATTENDANCE
    # =========================

    

    path(
        'create-attendance-session/',
        views.create_attendance_session,
        name='create_attendance_session'
    ),

    path(
        'attendance-qr/<int:session_id>/',
        views.attendance_qr,
        name='attendance_qr'
    ),

    path(
        'scan-attendance/<int:session_id>/',
        views.scan_attendance,
        name='scan_attendance'
    ),

    path(
        'attendance-qr-image/<int:session_id>/',
        views.attendance_qr_image,
        name='attendance_qr_image'
    ),


    # =========================
    # TEACHER ATTENDANCE REGISTER
    # =========================

    path(
        'attendance-register/',
        views.attendance_register,
        name='attendance_register'
    ),

    path(
        'attendance-register/<int:session_id>/',
        views.attendance_register_session,
        name='attendance_register_session'
    ),


    # =========================
    # QUIZ
    # =========================

    path(
        'create-quiz/',
        views.create_quiz,
        name='create_quiz'
    ),

    path(
        'add-question/<int:quiz_id>/',
        views.add_question,
        name='add_question'
    ),

    path(
        'manage-quizzes/',
        views.manage_quizzes,
        name='manage_quizzes'
    ),

    path(
        'manage-questions/<int:quiz_id>/',
        views.manage_questions,
        name='manage_questions'
    ),


    # =========================
    # PUBLISH QUIZ
    # =========================

    path(
        'publish-quiz/<int:quiz_id>/',
        views.publish_quiz,
        name='publish_quiz'
    ),


    # =========================
    # QUESTIONS
    # =========================

    path(
        'edit-question/<int:question_id>/',
        views.edit_question,
        name='edit_question'
    ),

    path(
        'delete-question/<int:question_id>/',
        views.delete_question,
        name='delete_question'
    ),


    # =========================
    # TEACHER QUIZ RESULTS
    # =========================

    path(
        'teacher-quiz-results/<int:quiz_id>/',
        views.teacher_quiz_results,
        name='teacher_quiz_results'
    ),

]