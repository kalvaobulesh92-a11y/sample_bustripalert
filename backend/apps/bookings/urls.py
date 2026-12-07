from django.urls import path

from .views import (
    BookingCancelView,
    BookingDetailView,
    BookingListCreateView,
    OperatorBookingListView,
    OperatorTicketValidationView,
    SimulatePaymentView,
)

urlpatterns = [
    path("bookings/", BookingListCreateView.as_view(), name="bookings"),
    path("bookings/<int:pk>/", BookingDetailView.as_view(), name="booking-detail"),
    path("bookings/<int:pk>/cancel/", BookingCancelView.as_view(), name="booking-cancel"),
    path("bookings/<int:pk>/simulate-payment/", SimulatePaymentView.as_view(), name="simulate-payment"),
    path("operator/bookings/", OperatorBookingListView.as_view(), name="operator-bookings"),
    path("operator/tickets/validate/", OperatorTicketValidationView.as_view(), name="operator-ticket-validate"),
]
