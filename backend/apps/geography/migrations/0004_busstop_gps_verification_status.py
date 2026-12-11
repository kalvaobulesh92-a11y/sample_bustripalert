from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("geography", "0003_route_geometry_status_route_route_data_source_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="busstop",
            name="gps_verification_status",
            field=models.CharField(
                choices=[("PENDING", "Pending Verification"), ("VERIFIED", "Verified"), ("REJECTED", "Rejected")],
                db_index=True,
                default="PENDING",
                max_length=20,
            ),
        ),
    ]
