import factory
from factory.django import DjangoModelFactory

from accounts.tests.factories import UserFactory
from profiles.models import ElderProfile


class ElderProfileFactory(DjangoModelFactory):
    class Meta:
        model = ElderProfile

    owner = factory.SubFactory(UserFactory)
    name = factory.Faker("name")
    age = factory.Faker("random_int", min=60, max=90)
    gender = "male"
    medical_conditions = "Diabetes"
    address = factory.Faker("address")
    emergency_contact_name = factory.Faker("name")
    emergency_contact_phone = factory.Sequence(lambda n: f"+9197654{n:05d}")
