from django.urls import path

from .views import ElderProfileDetailView, ElderProfileListCreateView

urlpatterns = [
    path("", ElderProfileListCreateView.as_view(), name="elder-list-create"),
    path("<uuid:pk>/", ElderProfileDetailView.as_view(), name="elder-detail"),
]
