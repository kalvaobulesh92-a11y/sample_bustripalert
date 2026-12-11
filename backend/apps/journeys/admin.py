from django.contrib import admin
from apps.journeys.models import Journey, JourneyProviderReference, JourneyStop

admin.site.register(Journey)
admin.site.register(JourneyStop)
admin.site.register(JourneyProviderReference)
