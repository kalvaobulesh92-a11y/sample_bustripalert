from django.urls import path

from .views import CustomerDemoBookingListView, CustomerDemoPassengerResponseView

urlpatterns = [
    path("bookings/", CustomerDemoBookingListView.as_view(), name="customer-demo-bookings"),
    path(
        "bookings/<int:booking_id>/responses/",
        CustomerDemoPassengerResponseView.as_view(),
        name="customer-demo-booking-responses",
    ),
]
