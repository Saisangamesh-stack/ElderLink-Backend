import factory
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from factory.django import DjangoModelFactory

from accounts.tests.factories import UserFactory
from bookings.models import Booking, BookingStatus
from catalog.models import Service, ServiceCategory
from profiles.tests.factories import ElderProfileFactory


class ServiceFactory(DjangoModelFactory):
    class Meta:
        model = Service

    name = factory.Sequence(lambda n: f"Service {n}")
    category = ServiceCategory.HOSPITAL_VISIT
    description = "Test description"
    base_price = Decimal("500.00")
    duration_minutes = 120
    is_active = True


class BookingFactory(DjangoModelFactory):
    class Meta:
        model = Booking

    customer = factory.SubFactory(UserFactory, role="customer")
    elder = factory.SubFactory(ElderProfileFactory)
    service = factory.SubFactory(ServiceFactory)
    caretaker = None
    status = BookingStatus.PENDING
    scheduled_at = factory.LazyFunction(lambda: timezone.now() + timedelta(days=2))
    address = factory.Faker("address")
    notes = ""
    amount = Decimal("500.00")
