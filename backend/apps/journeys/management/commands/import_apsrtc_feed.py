import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.journeys.integrations.importers import (
    file_version,
    import_authorized_services,
    mark_import_failed,
    mark_import_succeeded,
    parse_apsrtc_feed,
    start_import_attempt,
)
from apps.journeys.models import RTCFeed


class Command(BaseCommand):
    help = "Import an explicitly authorized APSRTC service feed in the documented JSON adapter format."

    def add_arguments(self, parser):
        parser.add_argument("--feed", required=True, help="Path to the authorized JSON feed.")
        parser.add_argument("--source-url", required=True, help="HTTPS provenance URL for the feed.")
        parser.add_argument("--source-name", default="Authorized APSRTC-compatible feed")
        parser.add_argument("--attribution", required=True, help="Attribution required by the feed terms.")
        parser.add_argument(
            "--confirm-authorized-use",
            action="store_true",
            help="Confirm that the feed's access and data-use terms permit this import.",
        )

    def handle(self, *args, **options):
        path = Path(options["feed"])
        attempt = start_import_attempt(
            provider=RTCFeed.Provider.APSRTC,
            source_type=RTCFeed.SourceType.AUTHORIZED,
            source_name=options["source_name"],
            source_url=options["source_url"],
        )
        try:
            if not options["confirm_authorized_use"]:
                raise ValueError("Confirm the source's authorization and data-use terms to import this feed.")
            if not path.is_file():
                raise ValueError(f"APSRTC feed not found: {path}")
            version = file_version(path)
            entries = parse_apsrtc_feed(path)
            feed, count = import_authorized_services(
                provider=RTCFeed.Provider.APSRTC,
                source_type=RTCFeed.SourceType.AUTHORIZED,
                source_name=options["source_name"],
                version=version,
                source_url=options["source_url"],
                attribution=options["attribution"],
                entries=entries,
                rights_confirmed=True,
                verified=False,
            )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            mark_import_failed(attempt, str(error))
            raise CommandError(f"APSRTC feed import failed: {error}") from error

        mark_import_succeeded(attempt, feed=feed, record_count=count)
        self.stdout.write(self.style.SUCCESS(
            f"APSRTC feed {feed.version[:12]} imported with {count} unverified service records. "
            "A staff reviewer must verify the services before operators can select them."
        ))
