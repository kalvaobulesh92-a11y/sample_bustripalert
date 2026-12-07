import zipfile
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.journeys.integrations.importers import (
    file_version,
    import_authorized_services,
    mark_import_failed,
    mark_import_succeeded,
    parse_apsrtc_gtfs,
    start_import_attempt,
)
from apps.journeys.models import RTCFeed


class Command(BaseCommand):
    help = "Import an explicitly licensed community APSRTC GTFS snapshot as unofficial data."

    def add_arguments(self, parser):
        parser.add_argument("--feed", required=True, help="Path to the reviewed GTFS ZIP archive.")
        parser.add_argument("--source-url", required=True, help="HTTPS page for the dataset.")
        parser.add_argument("--source-name", required=True, help="Dataset maintainer/source name.")
        parser.add_argument("--attribution", required=True, help="Attribution required by the dataset licence.")
        parser.add_argument("--license-name", required=True, help="Exact licence name.")
        parser.add_argument("--license-url", required=True, help="HTTPS URL for the licence text.")
        parser.add_argument("--data-as-of", required=True, help="Dataset's stated date in YYYY-MM-DD format.")
        parser.add_argument("--freshness-note", required=True, help="Review of source date and update cadence.")
        parser.add_argument(
            "--confirm-authorized-use",
            action="store_true",
            help="Confirm that the dataset's terms permit this use.",
        )
        parser.add_argument(
            "--confirm-community-licence",
            action="store_true",
            help="Confirm that licence, attribution, freshness and quality were reviewed.",
        )

    def handle(self, *args, **options):
        path = Path(options["feed"])
        attempt = start_import_attempt(
            provider=RTCFeed.Provider.APSRTC,
            source_type=RTCFeed.SourceType.COMMUNITY,
            source_name=options["source_name"],
            source_url=options["source_url"],
        )
        try:
            if not options["confirm_authorized_use"] or not options["confirm_community_licence"]:
                raise ValueError(
                    "Confirm authorized use and review the community licence, attribution, freshness and quality."
                )
            if not path.is_file():
                raise ValueError(f"GTFS archive not found: {path}")
            data_as_of = date.fromisoformat(options["data_as_of"])
            version = file_version(path)
            entries = parse_apsrtc_gtfs(path)
            feed, count = import_authorized_services(
                provider=RTCFeed.Provider.APSRTC,
                source_type=RTCFeed.SourceType.COMMUNITY,
                source_name=options["source_name"],
                version=version,
                source_url=options["source_url"],
                attribution=options["attribution"],
                license_name=options["license_name"],
                license_url=options["license_url"],
                data_as_of=data_as_of,
                freshness_note=options["freshness_note"],
                entries=entries,
                rights_confirmed=True,
                verified=False,
            )
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            mark_import_failed(attempt, str(error))
            raise CommandError(f"Community APSRTC GTFS import failed: {error}") from error

        mark_import_succeeded(attempt, feed=feed, record_count=count)
        self.stdout.write(self.style.SUCCESS(
            f"Imported {count} unverified community APSRTC service records from "
            f"{feed.source_name} ({feed.version[:12]}). APSRTC does not endorse this data."
        ))
