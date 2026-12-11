from django.contrib import admin
from apps.support.models import SupportMessage, SupportRequest, SupportStatusHistory

admin.site.register(SupportRequest)
admin.site.register(SupportMessage)
admin.site.register(SupportStatusHistory)
