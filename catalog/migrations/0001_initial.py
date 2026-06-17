import uuid

from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Service",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=255, unique=True)),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("hospital_visit", "Hospital Visit & Safe Drop"),
                            ("health_checkup", "Annual Health Check-Up"),
                            ("medicine_management", "Medicine Management"),
                            ("outing", "Temple Visit / Outing"),
                        ],
                        default="hospital_visit",
                        max_length=50,
                    ),
                ),
                ("description", models.TextField()),
                ("base_price", models.DecimalField(decimal_places=2, help_text="Price in INR", max_digits=10)),
                ("duration_minutes", models.PositiveIntegerField(help_text="Typical duration in minutes")),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Service",
                "verbose_name_plural": "Services",
                "ordering": ["name"],
            },
        ),
    ]
