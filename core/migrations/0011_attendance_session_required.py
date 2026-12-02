# Step 3 of 3: every attendance record must belong to a session, and a
# student can have only ONE record per session (no duplicates).

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0010_backfill_attendance_sessions'),
    ]

    operations = [
        migrations.AlterField(
            model_name='attendance',
            name='session',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='records',
                to='core.attendancesession',
            ),
        ),
        migrations.AddConstraint(
            model_name='attendance',
            constraint=models.UniqueConstraint(
                fields=('student', 'session'),
                name='unique_attendance_per_student_session',
            ),
        ),
    ]
