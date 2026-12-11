from django.apps import AppConfig


class InternalDemoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.internal_demo"
    verbose_name = "Internal Demo Control"
