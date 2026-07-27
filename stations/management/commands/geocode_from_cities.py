"""
Assign approximate lat/lng to fuel stations by matching city + state
against a US cities reference CSV, then export a JSON fixture for reviewers.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from stations.models import FuelStation


def _norm(value: str) -> str:
    return " ".join(value.strip().lower().replace(".", "").split())


class Command(BaseCommand):
    help = (
        "Geocode stations via city/state centroids from data/us_cities.csv "
        "and write data/stations_coordinates.json"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--cities-csv",
            type=str,
            default=str(settings.US_CITIES_CSV),
            help="Path to US cities CSV with CITY, STATE_CODE, LATITUDE, LONGITUDE",
        )
        parser.add_argument(
            "--output",
            type=str,
            default=str(settings.STATIONS_COORDINATES_FIXTURE),
            help="Output JSON fixture path",
        )

    def handle(self, *args, **options):
        cities_path = Path(options["cities_csv"])
        output_path = Path(options["output"])

        if not cities_path.exists():
            raise CommandError(
                f"Cities CSV not found: {cities_path}. "
                "Place us_cities.csv under data/ first."
            )

        lookup: dict[tuple[str, str], tuple[float, float]] = {}
        with cities_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                key = (_norm(row["CITY"]), row["STATE_CODE"].strip().upper())
                # Prefer first occurrence; dataset is generally unique enough
                if key not in lookup:
                    lookup[key] = (float(row["LATITUDE"]), float(row["LONGITUDE"]))

        matched = 0
        unmatched = 0
        fixture_rows = []

        for station in FuelStation.objects.all().iterator():
            key = (_norm(station.city), station.state.strip().upper())
            coords = lookup.get(key)
            if not coords:
                unmatched += 1
                continue

            lat, lng = coords
            station.latitude = lat
            station.longitude = lng
            station.geocoded = True
            station.save(update_fields=["latitude", "longitude", "geocoded", "updated_at"])
            fixture_rows.append(
                {
                    "opis_id": station.opis_id,
                    "latitude": lat,
                    "longitude": lng,
                }
            )
            matched += 1

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(
                {
                    "source": "city_state_centroid_match",
                    "note": (
                        "Coordinates are approximate city centroids for fast setup. "
                        "For street-level accuracy, run geocode_stations (Nominatim)."
                    ),
                    "stations": fixture_rows,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Geocoded {matched} stations ({unmatched} unmatched). "
                f"Wrote {output_path}"
            )
        )
