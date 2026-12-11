from django.contrib import admin
from apps.internal_demo.models import DemoEventLog, DemoMovementEvent, DemoSession

admin.site.register(DemoSession)
admin.site.register(DemoMovementEvent)
admin.site.register(DemoEventLog)
