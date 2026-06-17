"""
Seed the four canonical ElderLink services.

Usage:
    python manage.py seed_services
    python manage.py seed_services --reset   # deletes existing before seeding
"""
from django.core.management.base import BaseCommand

from catalog.models import Service, ServiceCategory

SERVICES = [
    {
        "name": "Hospital Visit & Safe Drop",
        "category": ServiceCategory.HOSPITAL_VISIT,
        "description": (
            "A trained caretaker accompanies your elder to their hospital appointment, "
            "ensures safe transit, assists with registration and discharge, and returns "
            "them home safely."
        ),
        "base_price": "799.00",
        "duration_minutes": 240,
    },
    {
        "name": "Annual Health Check-Up",
        "category": ServiceCategory.HEALTH_CHECKUP,
        "description": (
            "Comprehensive annual health screening including blood panel, BP monitoring, "
            "ECG, and a physician consultation. Results summarised and shared with family."
        ),
        "base_price": "1499.00",
        "duration_minutes": 360,
    },
    {
        "name": "Medicine Management",
        "category": ServiceCategory.MEDICINE_MANAGEMENT,
        "description": (
            "Daily/weekly visit to organise medicines into a pill organiser, verify dosages "
            "against the prescription, and send a refill reminder to the family 7 days "
            "before stock runs out."
        ),
        "base_price": "299.00",
        "duration_minutes": 30,
    },
    {
        "name": "Temple Visit / Outing",
        "category": ServiceCategory.OUTING,
        "description": (
            "A compassionate caretaker accompanies your elder for a temple visit, park "
            "stroll, or any local outing of their choice, providing mobility support and "
            "companionship throughout."
        ),
        "base_price": "499.00",
        "duration_minutes": 180,
    },
]


class Command(BaseCommand):
    help = "Seed the four canonical ElderLink services"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all existing services before seeding",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            deleted, _ = Service.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Deleted {deleted} existing service(s)."))

        created_count = 0
        for data in SERVICES:
            _, created = Service.objects.update_or_create(
                name=data["name"],
                defaults={k: v for k, v in data.items() if k != "name"},
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f"  Created: {data['name']}"))
            else:
                self.stdout.write(f"  Updated: {data['name']}")

        self.stdout.write(
            self.style.SUCCESS(
                f"\nDone — {created_count} created, {len(SERVICES) - created_count} updated."
            )
        )
