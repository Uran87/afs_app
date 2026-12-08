from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0002_alter_document_doc_type"),
    ]

    operations = [
        migrations.AlterField(
            model_name="document",
            name="doc_type",
            field=models.CharField(
                choices=[
                    ("permission", "Разрешение на АФС"),
                    ("control_act", "Акт контрольного просмотра АФС"),
                ],
                max_length=32,
                verbose_name="Тип документа",
            ),
        ),
    ]
