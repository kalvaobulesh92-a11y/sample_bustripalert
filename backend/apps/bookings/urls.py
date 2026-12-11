"""Booking & simulated payment URLs."""

from django.urls import path
from apps.bookings.views import (
    BookingCancelView,
    BookingDetailView,
    BookingListCreateView,
    CustomerPaymentHistoryView,
)

urlpatterns = [
    path("", BookingListCreateView.as_view(), name="bookings-list-create"),
    path("payments/", CustomerPaymentHistoryView.as_view(), name="bookings-payments"),
    path("<int:pk>/", BookingDetailView.as_view(), name="bookings-detail"),
    path("<int:pk>/cancel/", BookingCancelView.as_view(), name="bookings-cancel"),
]
