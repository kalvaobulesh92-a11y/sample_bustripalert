from django.core.management.base import BaseCommand, CommandError

from apps.geography.datasets import (
    DatasetValidationError,
    import_hyderabad_dataset,
    load_hyderabad_dataset,
)


class Command(BaseCommand):
    help = "Import the validated Hyderabad route dataset idempotently."

    def handle(self, *args, **options):
        try:
            result = import_hyderabad_dataset(load_hyderabad_dataset())
        except DatasetValidationError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(
            "Imported {location_count} locations, {route_count} routes, "
            "{route_stop_count} ordered route stops ({created_locations} new locations, "
            "{updated_locations} updated locations, {created_routes} new routes, "
            "{updated_routes} updated routes).".format(**result)
        ))
