# Step 1 of 3: add the new columns (all safe for existing data).
#   * Student.student_class / Student.section
#   * AttendanceSession.student_class / AttendanceSession.section
#   * Attendance.session (temporarily nullable, filled in by migration 0010)

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0008_quiz_attendance_session_quiz_quiz_type'),
    ]

    operations = [
        migrations.AddField(
            model_name='student',
            name='student_class',
            field=models.CharField(blank=True, default='', max_length=50),
        ),
        migrations.AddField(
            model_name='student',
            name='section',
            field=models.CharField(blank=True, default='', max_length=20),
        ),
        migrations.AddField(
            model_name='attendancesession',
            name='student_class',
            field=models.CharField(blank=True, default='', max_length=50),
        ),
        migrations.AddField(
            model_name='attendancesession',
            name='section',
            field=models.CharField(blank=True, default='', max_length=20),
        ),
        migrations.AddField(
            model_name='attendance',
            name='session',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='records',
                to='core.attendancesession',
            ),
        ),
    ]
