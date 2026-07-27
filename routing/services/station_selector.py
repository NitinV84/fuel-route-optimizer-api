"""Find fuel stations near a route corridor and project them onto route distance."""

from __future__ import annotations

from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from django.conf import settings

from stations.models import FuelStation


@dataclass(frozen=True)
class RouteStation:
    station: FuelStation
    distance_from_start_miles: float
    distance_from_route_miles: float


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 points in miles."""
    r = 3958.8
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    return 2 * r * asin(sqrt(a))


def _route_length_miles(coordinates: list[tuple[float, float]]) -> list[float]:
    """Cumulative miles at each polyline vertex. coordinates are (lng, lat)."""
    if not coordinates:
        return []
    cumulative = [0.0]
    for i in range(1, len(coordinates)):
        lng1, lat1 = coordinates[i - 1]
        lng2, lat2 = coordinates[i]
        cumulative.append(cumulative[-1] + haversine_miles(lat1, lng1, lat2, lng2))
    return cumulative


def project_point_onto_route(
    lat: float,
    lng: float,
    coordinates: list[tuple[float, float]],
    cumulative_miles: list[float],
) -> tuple[float, float]:
    """
    Approximate projection: nearest route vertex.
    Returns (distance_along_route_miles, distance_from_route_miles).
    """
    best_along = 0.0
    best_offset = float("inf")
    for i, (rlng, rlat) in enumerate(coordinates):
        offset = haversine_miles(lat, lng, rlat, rlng)
        if offset < best_offset:
            best_offset = offset
            best_along = cumulative_miles[i]
    return best_along, best_offset


def find_stations_along_route(
    coordinates: list[tuple[float, float]],
    corridor_miles: float | None = None,
) -> list[RouteStation]:
    """
    Return geocoded stations within corridor_miles of the route,
    sorted by distance from start.
    """
    if not coordinates:
        return []

    corridor = corridor_miles if corridor_miles is not None else settings.ROUTE_CORRIDOR_MILES
    cumulative = _route_length_miles(coordinates)

    lngs = [c[0] for c in coordinates]
    lats = [c[1] for c in coordinates]
    
    pad = corridor / 69.0
    min_lat, max_lat = min(lats) - pad, max(lats) + pad
    min_lng, max_lng = min(lngs) - pad, max(lngs) + pad

    candidates = FuelStation.objects.filter(
        geocoded=True,
        latitude__gte=min_lat,
        latitude__lte=max_lat,
        longitude__gte=min_lng,
        longitude__lte=max_lng,
    )

    results: list[RouteStation] = []
    for station in candidates.iterator():
        along, offset = project_point_onto_route(
            station.latitude,
            station.longitude,
            coordinates,
            cumulative,
        )
        if offset <= corridor:
            results.append(
                RouteStation(
                    station=station,
                    distance_from_start_miles=along,
                    distance_from_route_miles=offset,
                )
            )

    results.sort(key=lambda item: item.distance_from_start_miles)
    return results
