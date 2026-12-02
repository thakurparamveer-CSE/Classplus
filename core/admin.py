from django.contrib import admin
from .models import Teacher, Student, Attendance, AttendanceSession

admin.site.register(Teacher)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("student_id", "user", "student_class", "section")
    list_filter = ("student_class", "section")
    search_fields = ("student_id", "user__username", "user__first_name", "user__last_name")


@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
    list_display = ("subject", "student_class", "section", "teacher", "date", "active")
    list_filter = ("date", "student_class", "section", "teacher")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "session", "subject", "date", "status")
    list_filter = ("date", "status")
