"""OSRM routing client — ideally one external call per API request."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from django.conf import settings


class RouteClientError(Exception):
    """Raised when the routing provider fails or returns no route."""


@dataclass(frozen=True)
class RouteResult:
    distance_miles: float
    duration_seconds: float
    geometry: dict[str, Any]
    coordinates: list[tuple[float, float]]


class OsrmRouteClient:
    """
    Free public OSRM demo server.
    Docs: https://project-osrm.org/
    """

    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.OSRM_BASE_URL).rstrip("/")

    def get_route(
        self,
        start_lat: float,
        start_lng: float,
        end_lat: float,
        end_lng: float,
    ) -> RouteResult:
        coords = f"{start_lng},{start_lat};{end_lng},{end_lat}"
        url = f"{self.base_url}/route/v1/driving/{coords}"
        params = {
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPError as exc:
            raise RouteClientError(f"OSRM request failed: {exc}") from exc

        if payload.get("code") != "Ok" or not payload.get("routes"):
            raise RouteClientError(f"OSRM returned no route: {payload.get('code')}")

        route = payload["routes"][0]
        geometry = route["geometry"]
        coordinates = [tuple(c) for c in geometry.get("coordinates", [])]
        meters = float(route["distance"])
        seconds = float(route["duration"])

        return RouteResult(
            distance_miles=meters / 1609.344,
            duration_seconds=seconds,
            geometry=geometry,
            coordinates=coordinates,
        )
