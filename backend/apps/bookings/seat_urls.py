"""Seat hold URLs."""

from django.urls import path
from apps.bookings.views import SeatHoldView

urlpatterns = [
    path("hold/", SeatHoldView.as_view(), name="seats-hold"),
]
