from django.contrib import admin
from apps.tracking.models import GPSLocation, VehicleTrackingSession

admin.site.register(VehicleTrackingSession)
admin.site.register(GPSLocation)
