"""
One-time geocoding of fuel stations via Nominatim (OpenStreetMap).

Run offline / during setup — not on every API request.
Respect Nominatim usage policy (~1 request/second).
"""

from __future__ import annotations

import time

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand

from stations.models import FuelStation


class Command(BaseCommand):
    help = "Geocode FuelStation rows that are missing latitude/longitude"

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=0,
            help="Max stations to geocode this run (0 = all pending)",
        )
        parser.add_argument(
            "--sleep",
            type=float,
            default=1.1,
            help="Seconds between Nominatim requests (default 1.1)",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Re-geocode stations that already have coordinates",
        )

    def handle(self, *args, **options):
        qs = FuelStation.objects.all().order_by("id")
        if not options["force"]:
            qs = qs.filter(geocoded=False)

        limit = options["limit"]
        if limit > 0:
            qs = qs[:limit]

        total = qs.count() if not hasattr(qs, "_result_cache") else len(list(qs))
        stations = list(qs)
        total = len(stations)

        if total == 0:
            self.stdout.write(self.style.WARNING("No stations to geocode."))
            return

        self.stdout.write(f"Geocoding {total} stations...")
        success = 0
        failed = 0

        headers = {"User-Agent": settings.NOMINATIM_USER_AGENT}
        base = settings.NOMINATIM_BASE_URL.rstrip("/")

        with httpx.Client(timeout=30.0, headers=headers) as client:
            for index, station in enumerate(stations, start=1):
                query = f"{station.address}, {station.city}, {station.state}, USA"
                try:
                    response = client.get(
                        f"{base}/search",
                        params={
                            "q": query,
                            "format": "json",
                            "limit": 1,
                            "countrycodes": "us",
                        },
                    )
                    response.raise_for_status()
                    results = response.json()
                    if results:
                        station.latitude = float(results[0]["lat"])
                        station.longitude = float(results[0]["lon"])
                        station.geocoded = True
                        station.save(
                            update_fields=[
                                "latitude",
                                "longitude",
                                "geocoded",
                                "updated_at",
                            ]
                        )
                        success += 1
                        status = "ok"
                    else:
                        failed += 1
                        status = "no-result"
                except Exception as exc:  # noqa: BLE001 — log and continue batch
                    failed += 1
                    status = f"error:{exc}"

                self.stdout.write(f"[{index}/{total}] {station.opis_id} {status}")
                time.sleep(options["sleep"])

        self.stdout.write(
            self.style.SUCCESS(f"Geocoding finished. success={success} failed={failed}")
        )
