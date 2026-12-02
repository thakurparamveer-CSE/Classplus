from django.contrib.auth.models import User
from django.db import models


# =========================
# STUDENT
# =========================

class Student(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    student_id = models.CharField(
        max_length=20,
        unique=True
    )

    # Class (e.g. "SE", "10", "B.Tech 2nd Year") and Section (e.g. "A")
    student_class = models.CharField(
        max_length=50,
        blank=True,
        default=""
    )

    section = models.CharField(
        max_length=20,
        blank=True,
        default=""
    )

    def __str__(self):
        return self.student_id


# =========================
# TEACHER
# =========================

class Teacher(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    teacher_id = models.CharField(
        max_length=20,
        unique=True
    )

    def __str__(self):
        return self.teacher_id


# =========================
# ATTENDANCE
# =========================

class Attendance(models.Model):
    """
    One row = one student attended one specific lecture (AttendanceSession).

    Because every record points to its own AttendanceSession, two lectures of
    the same subject on the same day are always stored as two separate rows.
    """

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE
    )

    # The lecture this record belongs to
    session = models.ForeignKey(
        "AttendanceSession",
        on_delete=models.CASCADE,
        related_name="records"
    )

    # Kept for backward compatibility; filled automatically from the session
    subject = models.CharField(
        max_length=100
    )

    date = models.DateField()

    status = models.BooleanField(
        default=True
    )

    marked_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "session"],
                name="unique_attendance_per_student_session"
            )
        ]

    def save(self, *args, **kwargs):
        if self.session_id:
            if not self.subject:
                self.subject = self.session.subject
            if not self.date:
                self.date = self.session.date
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.student.student_id} - "
            f"{self.subject} - "
            f"{self.date}"
        )


# =========================
# ATTENDANCE SESSION
# =========================

class AttendanceSession(models.Model):

    subject = models.CharField(
        max_length=100
    )

    # Which class and section this lecture is for
    student_class = models.CharField(
        max_length=50,
        blank=True,
        default=""
    )

    section = models.CharField(
        max_length=20,
        blank=True,
        default=""
    )

    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.CASCADE
    )

    session_code = models.CharField(
        max_length=100,
        unique=True
    )

    date = models.DateField()

    active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return (
            f"{self.subject} - {self.student_class} "
            f"{self.section} - {self.date}"
        )


# =========================
# QUIZ
# =========================

class Quiz(models.Model):

    QUIZ_TYPE_CHOICES = [
        ("revision", "Revision Quiz"),
        ("engagement", "Engagement Quiz"),
    ]

    title = models.CharField(
        max_length=200
    )

    subject = models.CharField(
        max_length=100
    )

    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.CASCADE
    )

    quiz_type = models.CharField(
        max_length=20,
        choices=QUIZ_TYPE_CHOICES,
        default="revision"
    )

    attendance_session = models.ForeignKey(
        AttendanceSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quizzes"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    active = models.BooleanField(
        default=True
    )

    def __str__(self):
        return self.title


# =========================
# QUESTION
# =========================

class Question(models.Model):

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE
    )

    question_text = models.TextField()

    option_a = models.CharField(
        max_length=200
    )

    option_b = models.CharField(
        max_length=200
    )

    option_c = models.CharField(
        max_length=200
    )

    option_d = models.CharField(
        max_length=200
    )

    correct_option = models.CharField(
        max_length=1
    )

    def __str__(self):
        return self.question_text


# =========================
# QUIZ ATTEMPT
# =========================

class QuizAttempt(models.Model):

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE
    )

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE
    )

    score = models.IntegerField()

    total_questions = models.IntegerField()

    question_data = models.JSONField(
        default=list
    )

    submitted_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):

        return (
            f"{self.student.student_id} - "
            f"{self.quiz.title} - "
            f"{self.score}/{self.total_questions}"
        )