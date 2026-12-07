import zipfile
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.journeys.integrations.importers import (
    TGSRTC_ATTRIBUTION,
    TGSRTC_OPEN_DATA_URL,
    file_version,
    import_authorized_services,
    mark_import_failed,
    mark_import_succeeded,
    parse_tgsrtc_gtfs,
    start_import_attempt,
)
from apps.journeys.models import RTCFeed


class Command(BaseCommand):
    help = "Import an official TGSRTC GTFS archive downloaded under its published terms."

    def add_arguments(self, parser):
        parser.add_argument("--feed", required=True, help="Path to the downloaded GTFS ZIP archive.")
        parser.add_argument(
            "--accept-tgsrtc-terms",
            action="store_true",
            help="Confirm acceptance of the current TGSRTC open-data terms.",
        )

    def handle(self, *args, **options):
        path = Path(options["feed"])
        attempt = start_import_attempt(
            provider=RTCFeed.Provider.TGSRTC,
            source_type=RTCFeed.SourceType.OFFICIAL,
            source_name="TGSRTC Open Data GTFS",
            source_url=TGSRTC_OPEN_DATA_URL,
        )
        try:
            if not options["accept_tgsrtc_terms"]:
                raise ValueError("Review the official terms and pass --accept-tgsrtc-terms to continue.")
            if not path.is_file():
                raise ValueError(f"GTFS archive not found: {path}")
            version = file_version(path)
            entries = parse_tgsrtc_gtfs(path)
            feed, count = import_authorized_services(
                provider=RTCFeed.Provider.TGSRTC,
                source_type=RTCFeed.SourceType.OFFICIAL,
                source_name="TGSRTC Open Data GTFS",
                version=version,
                source_url=TGSRTC_OPEN_DATA_URL,
                attribution=TGSRTC_ATTRIBUTION,
                entries=entries,
                rights_confirmed=True,
                verified=True,
            )
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            mark_import_failed(attempt, str(error))
            raise CommandError(f"TGSRTC GTFS import failed: {error}") from error

        mark_import_succeeded(attempt, feed=feed, record_count=count)
        self.stdout.write(self.style.SUCCESS(
            f"TGSRTC feed {feed.version[:12]} imported with {count} service records."
        ))
