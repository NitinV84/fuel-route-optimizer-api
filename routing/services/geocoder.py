"""Optional address geocoding for start/finish (counts toward external API budget)."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from django.conf import settings


class GeocodeError(Exception):
    pass


@dataclass(frozen=True)
class GeoPoint:
    latitude: float
    longitude: float
    display_name: str


def geocode_place(query: str) -> GeoPoint:
    headers = {"User-Agent": settings.NOMINATIM_USER_AGENT}
    base = settings.NOMINATIM_BASE_URL.rstrip("/")
    try:
        with httpx.Client(timeout=20.0, headers=headers) as client:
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
    except httpx.HTTPError as exc:
        raise GeocodeError(f"Geocoding failed for '{query}': {exc}") from exc

    if not results:
        raise GeocodeError(f"No US location found for '{query}'")

    item = results[0]
    return GeoPoint(
        latitude=float(item["lat"]),
        longitude=float(item["lon"]),
        display_name=item.get("display_name", query),
    )
