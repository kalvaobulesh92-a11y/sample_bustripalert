from django.urls import path

from .views import CustomerAlertHistoryView, PassengerResponseView

urlpatterns = [
    path("alerts/", CustomerAlertHistoryView.as_view(), name="alert-history"),
    path("bookings/<int:booking_id>/responses/", PassengerResponseView.as_view(), name="passenger-response"),
]
