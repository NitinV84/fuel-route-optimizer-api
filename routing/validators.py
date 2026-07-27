"""Location validation helpers."""

from __future__ import annotations

# Continental US + Alaska + Hawaii (approximate bounding box)
USA_LAT_MIN = 18.0
USA_LAT_MAX = 72.0
USA_LNG_MIN = -180.0
USA_LNG_MAX = -65.0

# Treat start/finish within this distance (miles) as the same location
SAME_POINT_THRESHOLD_MILES = 0.1


def is_in_usa(lat: float, lng: float) -> bool:
    return USA_LAT_MIN <= lat <= USA_LAT_MAX and USA_LNG_MIN <= lng <= USA_LNG_MAX


def validate_usa_coordinates(lat: float, lng: float, field_name: str) -> str | None:
    """Return an error message if coordinates are outside the USA, else None."""
    if not is_in_usa(lat, lng):
        return (
            f"{field_name} must be within the USA "
            f"(lat {USA_LAT_MIN}–{USA_LAT_MAX}, lng {USA_LNG_MIN}–{USA_LNG_MAX})."
        )
    return None


def are_same_location(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
    threshold_miles: float = SAME_POINT_THRESHOLD_MILES,
) -> bool:
    from routing.services.station_selector import haversine_miles

    return haversine_miles(lat1, lng1, lat2, lng2) <= threshold_miles
