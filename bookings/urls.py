from django.urls import path

from .views import (
    AssignCaretakerView,
    BookingCancelView,
    BookingDetailView,
    BookingListCreateView,
    BookingStatusUpdateView,
    BookingUpdateListCreateView,
)

urlpatterns = [
    path("", BookingListCreateView.as_view(), name="booking-list-create"),
    path("<uuid:pk>/", BookingDetailView.as_view(), name="booking-detail"),
    path("<uuid:pk>/status/", BookingStatusUpdateView.as_view(), name="booking-status-update"),
    path("<uuid:pk>/cancel/", BookingCancelView.as_view(), name="booking-cancel"),
    path("<uuid:pk>/assign/", AssignCaretakerView.as_view(), name="booking-assign"),
    path("<uuid:pk>/updates/", BookingUpdateListCreateView.as_view(), name="booking-updates"),
]
