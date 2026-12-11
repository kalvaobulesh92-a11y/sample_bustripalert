from django.contrib import admin
from apps.protection.models import AlertDispatchLog, PassengerResponse, ProtectionSession

admin.site.register(ProtectionSession)
admin.site.register(AlertDispatchLog)
admin.site.register(PassengerResponse)
