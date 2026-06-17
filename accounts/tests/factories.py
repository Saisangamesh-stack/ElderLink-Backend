import factory
from factory.django import DjangoModelFactory

from accounts.models import User


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    phone = factory.Sequence(lambda n: f"+9198765{n:05d}")
    name = factory.Faker("name")
    role = "customer"
    is_active = True
    is_staff = False
