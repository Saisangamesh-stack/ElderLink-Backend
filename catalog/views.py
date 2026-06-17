from rest_framework import generics, permissions

from accounts.permissions import IsAdminOrReadOnly

from .models import Service
from .serializers import ServiceSerializer


class ServiceListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/services/  — anyone authenticated can list
    POST /api/v1/services/  — admin only
    """

    serializer_class = ServiceSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        qs = Service.objects.all()
        if not self.request.user.role == "admin":
            qs = qs.filter(is_active=True)
        return qs


class ServiceDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/v1/services/{id}/
    PUT    /api/v1/services/{id}/  — admin only
    PATCH  /api/v1/services/{id}/  — admin only
    DELETE /api/v1/services/{id}/  — admin only
    """

    serializer_class = ServiceSerializer
    permission_classes = [IsAdminOrReadOnly]
    queryset = Service.objects.all()
