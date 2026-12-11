from django.contrib import admin
from apps.accounts.models import AdminProfile, AuditLog, CustomerProfile, User, UserPreferences

admin.site.register(User)
admin.site.register(CustomerProfile)
admin.site.register(AdminProfile)
admin.site.register(UserPreferences)
admin.site.register(AuditLog)
