from django.urls import path

from .views import (
    CustomerDemoBookingListView,
    CustomerDemoCallSimulationView,
    CustomerDemoPassengerResponseView,
)

urlpatterns = [
    path("bookings/", CustomerDemoBookingListView.as_view(), name="customer-demo-bookings"),
    path(
        "bookings/<int:booking_id>/responses/",
        CustomerDemoPassengerResponseView.as_view(),
        name="customer-demo-booking-responses",
    ),
    path(
        "bookings/<int:booking_id>/calls/<int:call_id>/",
        CustomerDemoCallSimulationView.as_view(),
        name="customer-demo-call-simulation",
    ),
]
