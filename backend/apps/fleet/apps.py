from django.apps import AppConfig


class FleetConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.fleet"
    verbose_name = "Operators & Fleet"

    def ready(self):
        import apps.fleet.signals  # noqa: F401
