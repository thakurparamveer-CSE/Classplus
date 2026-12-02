# Step 2 of 3: link every EXISTING attendance record to a lecture session.
#
# Old records only stored (student, subject, date). For each one we look for
# the AttendanceSession with the same subject and date:
#   * if several sessions match, we prefer the one whose engagement quiz the
#     student actually submitted, otherwise the earliest one;
#   * a student is never linked to the same session twice;
#   * if no session matches at all, an inactive "legacy" session is created so
#     that no attendance data is lost.

import uuid

from django.db import migrations


def link_existing_attendance(apps, schema_editor):
    Attendance = apps.get_model('core', 'Attendance')
    AttendanceSession = apps.get_model('core', 'AttendanceSession')
    Teacher = apps.get_model('core', 'Teacher')
    QuizAttempt = apps.get_model('core', 'QuizAttempt')

    # (student_id, session_id) pairs that are already taken
    used = set(
        Attendance.objects.filter(session__isnull=False)
        .values_list('student_id', 'session_id')
    )

    for record in Attendance.objects.filter(session__isnull=True).order_by('id'):

        candidates = list(
            AttendanceSession.objects.filter(
                subject=record.subject,
                date=record.date
            ).order_by('created_at', 'id')
        )
        candidates = [
            s for s in candidates
            if (record.student_id, s.id) not in used
        ]

        chosen = None

        # 1) prefer the session whose engagement quiz this student submitted
        for s in candidates:
            if QuizAttempt.objects.filter(
                student_id=record.student_id,
                quiz__attendance_session_id=s.id,
                quiz__quiz_type='engagement'
            ).exists():
                chosen = s
                break

        # 2) otherwise the earliest matching session
        if chosen is None and candidates:
            chosen = candidates[0]

        # 3) otherwise keep the data by creating an inactive legacy session
        if chosen is None:
            teacher = (
                Teacher.objects.filter(
                    attendancesession__subject=record.subject
                ).order_by('id').first()
                or Teacher.objects.order_by('id').first()
            )
            if teacher is None:
                # No teacher exists at all: nothing sensible to link to.
                record.delete()
                continue
            chosen = AttendanceSession.objects.create(
                subject=record.subject,
                teacher=teacher,
                session_code='legacy-%s-%s' % (record.pk, uuid.uuid4()),
                date=record.date,
                active=False,
            )

        record.session_id = chosen.id
        record.save(update_fields=['session'])
        used.add((record.student_id, chosen.id))


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0009_class_section_and_attendance_session'),
    ]

    operations = [
        migrations.RunPython(
            link_existing_attendance,
            migrations.RunPython.noop,
        ),
    ]
