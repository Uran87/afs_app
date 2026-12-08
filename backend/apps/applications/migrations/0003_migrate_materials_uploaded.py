from django.db import migrations


def forwards(apps, schema_editor):
    Application = apps.get_model("applications", "Application")
    StatusHistory = apps.get_model("applications", "StatusHistory")
    Application.objects.filter(status="materials_uploaded").update(status="permission_issued")
    StatusHistory.objects.filter(status="materials_uploaded").update(status="permission_issued")


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0002_alter_application_status_alter_statushistory_status"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
