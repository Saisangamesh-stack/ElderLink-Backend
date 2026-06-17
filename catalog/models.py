import uuid

from django.db import models


class ServiceCategory(models.TextChoices):
    HOSPITAL_VISIT = "hospital_visit", "Hospital Visit & Safe Drop"
    HEALTH_CHECKUP = "health_checkup", "Annual Health Check-Up"
    MEDICINE_MANAGEMENT = "medicine_management", "Medicine Management"
    OUTING = "outing", "Temple Visit / Outing"


class Service(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    category = models.CharField(
        max_length=50,
        choices=ServiceCategory.choices,
        default=ServiceCategory.HOSPITAL_VISIT,
    )
    description = models.TextField()
    base_price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price in INR")
    duration_minutes = models.PositiveIntegerField(help_text="Typical duration in minutes")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Service"
        verbose_name_plural = "Services"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def base_price_paise(self) -> int:
        """Amount in paise for Razorpay."""
        return int(self.base_price * 100)
