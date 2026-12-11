from django.contrib import admin
from apps.bookings.models import (
    Booking,
    BookingSeat,
    BookingStatusHistory,
    PaymentSimulation,
    SeatHold,
)

admin.site.register(SeatHold)
admin.site.register(Booking)
admin.site.register(BookingSeat)
admin.site.register(PaymentSimulation)
admin.site.register(BookingStatusHistory)
