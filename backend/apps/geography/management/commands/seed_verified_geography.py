"""Backwards-compatible alias delegating to `seed_geography`."""

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Alias for `seed_geography`."

    def handle(self, *args, **options):
        call_command("seed_geography", stdout=self.stdout, stderr=self.stderr)
