from django.db import migrations, models


def reassign_commission_users(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(role="commission").update(role="applicant")


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0003_alter_user_role"),
    ]

    operations = [
        migrations.RunPython(reassign_commission_users, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("applicant", "Заявитель"),
                    ("officer", "Офицер Конторы"),
                    ("chief", "Начальник Конторы"),
                    ("geodesy", "ГП «Белгеодезия»"),
                    ("admin", "Администратор"),
                    ("reviewer", "Рецензент"),
                    ("auditor", "Аудитор"),
                ],
                default="applicant",
                max_length=20,
                verbose_name="Роль",
            ),
        ),
    ]
