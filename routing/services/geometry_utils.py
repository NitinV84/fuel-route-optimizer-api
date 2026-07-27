"""Simplify route geometry for compact API responses."""

from __future__ import annotations

from typing import Any


def simplify_coordinates(
    coordinates: list[tuple[float, float]],
    max_points: int = 200,
) -> list[list[float]]:
    """
    Reduce polyline size for API responses while keeping overall shape.

    Evenly samples the full OSRM polyline (always keeps start and end).
    Full detail is still used internally for fuel-stop matching.
    """
    if not coordinates:
        return []
    if max_points < 2:
        max_points = 2
    if len(coordinates) <= max_points:
        return [[float(lng), float(lat)] for lng, lat in coordinates]

    last_index = len(coordinates) - 1
    step = last_index / (max_points - 1)
    sampled: list[list[float]] = []
    seen_indexes: set[int] = set()

    for i in range(max_points - 1):
        idx = round(i * step)
        if idx in seen_indexes:
            continue
        seen_indexes.add(idx)
        lng, lat = coordinates[idx]
        sampled.append([float(lng), float(lat)])

    end_lng, end_lat = coordinates[-1]
    if not sampled or sampled[-1] != [float(end_lng), float(end_lat)]:
        sampled.append([float(end_lng), float(end_lat)])

    return sampled


def build_response_geometry(
    coordinates: list[tuple[float, float]],
    max_points: int = 200,
) -> dict[str, Any]:
    """GeoJSON LineString suitable for map rendering, without huge payloads."""
    return {
        "type": "LineString",
        "coordinates": simplify_coordinates(coordinates, max_points=max_points),
    }
