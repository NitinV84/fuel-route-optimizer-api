"""Load precomputed station coordinates from the committed JSON fixture."""

from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from stations.models import FuelStation


class Command(BaseCommand):
    help = "Apply lat/lng from data/stations_coordinates.json onto FuelStation rows"

    def add_arguments(self, parser):
        parser.add_argument(
            "--fixture",
            type=str,
            default=str(settings.STATIONS_COORDINATES_FIXTURE),
            help="Path to stations_coordinates.json",
        )

    def handle(self, *args, **options):
        fixture_path = Path(options["fixture"])
        if not fixture_path.exists():
            raise CommandError(f"Fixture not found: {fixture_path}")

        payload = json.loads(fixture_path.read_text(encoding="utf-8"))
        stations = payload.get("stations", [])
        if not stations:
            raise CommandError("Fixture contains no stations")

        by_opis = {row["opis_id"]: row for row in stations}
        updated = 0
        missing = 0

        for station in FuelStation.objects.filter(opis_id__in=by_opis.keys()).iterator():
            row = by_opis[station.opis_id]
            station.latitude = float(row["latitude"])
            station.longitude = float(row["longitude"])
            station.geocoded = True
            station.save(update_fields=["latitude", "longitude", "geocoded", "updated_at"])
            updated += 1

        missing = len(by_opis) - updated
        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded coordinates for {updated} stations "
                f"(fixture entries with no DB row: {missing})"
            )
        )
