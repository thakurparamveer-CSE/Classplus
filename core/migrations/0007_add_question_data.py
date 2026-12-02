from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_quizattempt'),
    ]

    operations = [
        migrations.AddField(
            model_name='quizattempt',
            name='question_data',
            field=models.JSONField(default=list),
        ),
    ]