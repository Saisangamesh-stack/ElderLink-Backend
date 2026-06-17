from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="bookingupdate",
            name="photo",
            field=models.ImageField(blank=True, null=True, upload_to="booking_updates/"),
        ),
    ]
