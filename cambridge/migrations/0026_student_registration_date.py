from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('cambridge', '0025_registeredunits'),
    ]

    operations = [
        migrations.AddField(
            model_name='student',
            name='registration_date',
            field=models.DateField(default=django.utils.timezone.now, help_text='Date the student record was created/registered'),
            preserve_default=False,
        ),
    ]


