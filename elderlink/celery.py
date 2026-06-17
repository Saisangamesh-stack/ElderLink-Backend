import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "elderlink.settings.dev")

app = Celery("elderlink")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    # Check every hour for 24h and 2h reminders
    "check-booking-reminders": {
        "task": "bookings.tasks.check_and_send_reminders",
        "schedule": crontab(minute=0),
    },
    # Check daily for medicine refill reminders
    "medicine-refill-reminders": {
        "task": "bookings.tasks.send_medicine_refill_reminders",
        "schedule": crontab(hour=9, minute=0),
    },
}
