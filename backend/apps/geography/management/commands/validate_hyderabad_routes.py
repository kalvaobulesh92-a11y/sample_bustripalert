from django.core.management.base import BaseCommand, CommandError

from apps.geography.datasets import (
    DatasetValidationError,
    load_hyderabad_dataset,
    validate_hyderabad_payloads,
)


class Command(BaseCommand):
    help = "Validate the Hyderabad route JSON dataset without changing database records."

    def handle(self, *args, **options):
        try:
            counts = validate_hyderabad_payloads(load_hyderabad_dataset())
        except DatasetValidationError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(
            "Valid dataset: {location_count} locations, {route_count} routes, "
            "{route_stop_count} ordered route stops, {geometry_count} geometries.".format(**counts)
        ))
