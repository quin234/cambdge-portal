from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("cambridge", "0016_create_systemsettings"),
    ]

    operations = [
        migrations.AddField(
            model_name="registeredunits",
            name="is_checked",
            field=models.BooleanField(default=False, help_text="True if results have been entered for this registration."),
        ),
    ]
