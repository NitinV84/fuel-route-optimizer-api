"""Load fuel stations from the assessment CSV into the database."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from stations.models import FuelStation


class Command(BaseCommand):
    help = "Import truck stops and retail prices from data/fuel-prices.csv"

    def add_arguments(self, parser):
        parser.add_argument(
            "--csv",
            type=str,
            default=str(settings.FUEL_PRICES_CSV),
            help="Path to fuel prices CSV",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing FuelStation rows before import",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv"])
        if not csv_path.exists():
            raise CommandError(f"CSV not found: {csv_path}")

        if options["clear"]:
            deleted, _ = FuelStation.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Deleted {deleted} existing stations"))

        created = 0
        updated = 0
        skipped = 0

        with csv_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                try:
                    opis_id = int(row["OPIS Truckstop ID"].strip())
                    price = Decimal(row["Retail Price"].strip())
                except (KeyError, ValueError, InvalidOperation, AttributeError):
                    skipped += 1
                    continue

                defaults = {
                    "name": row["Truckstop Name"].strip(),
                    "address": row["Address"].strip(),
                    "city": row["City"].strip(),
                    "state": row["State"].strip().upper(),
                    "rack_id": int(row["Rack ID"]) if row.get("Rack ID", "").strip() else None,
                    "retail_price": price,
                }

                _, was_created = FuelStation.objects.update_or_create(
                    opis_id=opis_id,
                    defaults=defaults,
                )
                if was_created:
                    created += 1
                else:
                    updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Import done. created={created} updated={updated} skipped={skipped}"
            )
        )
