from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied

from accounts.models import Role
from accounts.permissions import IsAdmin

from .models import ElderProfile
from .serializers import ElderProfileSerializer


class ElderProfileListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/elders/   — list elder profiles (customer: own only; admin: all)
    POST /api/v1/elders/   — create elder profile (customer / admin)
    """

    serializer_class = ElderProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == Role.ADMIN:
            return ElderProfile.objects.select_related("owner").all()
        if user.role == Role.CUSTOMER:
            return ElderProfile.objects.filter(owner=user)
        # Caretakers have no elder profiles
        return ElderProfile.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        # Admins can create on behalf of any customer via owner_id query param
        if user.role == Role.ADMIN:
            owner_id = self.request.data.get("owner_id")
            from accounts.models import User

            owner = User.objects.get(pk=owner_id) if owner_id else user
            serializer.save(owner=owner)
        elif user.role == Role.CUSTOMER:
            serializer.save(owner=user)
        else:
            raise PermissionDenied("Caretakers cannot create elder profiles.")


class ElderProfileDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/v1/elders/{id}/
    PATCH  /api/v1/elders/{id}/
    DELETE /api/v1/elders/{id}/
    """

    serializer_class = ElderProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == Role.ADMIN:
            return ElderProfile.objects.select_related("owner").all()
        if user.role == Role.CUSTOMER:
            return ElderProfile.objects.filter(owner=user)
        return ElderProfile.objects.none()

    def perform_update(self, serializer):
        user = self.request.user
        obj = self.get_object()
        if user.role != Role.ADMIN and obj.owner != user:
            raise PermissionDenied
        serializer.save()

    def perform_destroy(self, instance):
        user = self.request.user
        if user.role != Role.ADMIN and instance.owner != user:
            raise PermissionDenied
        instance.delete()
