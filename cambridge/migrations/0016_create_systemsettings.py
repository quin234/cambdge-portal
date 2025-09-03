# Generated manually to create SystemSettings table

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('cambridge', '0015_add_nominal_roll_fields_only'),
    ]

    operations = [
        migrations.CreateModel(
            name='SystemSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nominal_roll_signing_enabled', models.BooleanField(default=False, help_text='Enable nominal roll signing for students')),
                ('max_semester_limit', models.IntegerField(default=6, help_text='Maximum semester limit for students')),
                ('teacher_self_assignment_enabled', models.BooleanField(default=False, help_text='Enable teachers to self-assign units')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'System Settings',
                'verbose_name_plural': 'System Settings',
                'db_table': 'cambridge_systemsettings',
            },
        ),
    ] 