import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    CUSTOMER = "customer", "Customer"
    CARETAKER = "caretaker", "Caretaker"
    ADMIN = "admin", "Admin"


class UserManager(BaseUserManager):
    def create_user(self, phone=None, email=None, name="", role=Role.CUSTOMER, password=None, **extra_fields):
        if not phone and not email:
            raise ValueError("Phone number or email is required")
        user = self.model(phone=phone, email=email, name=name, role=role, **extra_fields)
        user.set_unusable_password()  # OTP-only auth
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, name="", password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        user = self.model(phone=phone, name=name, role=Role.ADMIN, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=15, unique=True, db_index=True, null=True, blank=True)
    email = models.EmailField(unique=True, db_index=True, null=True, blank=True)
    name = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    push_token = models.CharField(max_length=255, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["name"]

    objects = UserManager()

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return f"{self.phone} ({self.role})"

    @property
    def is_customer(self):
        return self.role == Role.CUSTOMER

    @property
    def is_caretaker(self):
        return self.role == Role.CARETAKER

    @property
    def is_admin(self):
        return self.role == Role.ADMIN


class OTPRequest(models.Model):
    """Stores hashed OTPs for phone- or email-based authentication."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=15, db_index=True, null=True, blank=True)
    email = models.EmailField(db_index=True, null=True, blank=True)
    hashed_otp = models.CharField(max_length=256)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "OTP Request"
        verbose_name_plural = "OTP Requests"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["phone", "created_at"]),
            models.Index(fields=["email", "created_at"]),
        ]

    def __str__(self):
        return f"OTP for {self.phone or self.email} (used={self.is_used})"

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at
