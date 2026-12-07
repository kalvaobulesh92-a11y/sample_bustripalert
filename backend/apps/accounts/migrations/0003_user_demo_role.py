from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_phone_number"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("customer", "Customer"),
                    ("operator", "Operator"),
                    ("admin", "Platform admin"),
                    ("demo", "Internal demo"),
                ],
                default="customer",
                max_length=16,
            ),
        ),
    ]
