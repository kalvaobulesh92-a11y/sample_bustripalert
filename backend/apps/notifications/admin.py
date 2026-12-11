from django.contrib import admin
from apps.notifications.models import Notification, SimulatedCall, SimulatedSMS

admin.site.register(SimulatedCall)
admin.site.register(SimulatedSMS)
admin.site.register(Notification)
