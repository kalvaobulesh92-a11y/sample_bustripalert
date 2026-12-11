from django.contrib import admin
from apps.fleet.models import Bus, BusType, Operator, Seat

admin.site.register(Operator)
admin.site.register(BusType)
admin.site.register(Bus)
admin.site.register(Seat)
