"""Route response caching helpers."""

from __future__ import annotations

import hashlib
import json

from django.conf import settings
from django.core.cache import cache


def build_route_cache_key(resolved_start: dict, resolved_finish: dict) -> str:
    payload = {
        "start_lat": round(float(resolved_start["lat"]), 5),
        "start_lng": round(float(resolved_start["lng"]), 5),
        "finish_lat": round(float(resolved_finish["lat"]), 5),
        "finish_lng": round(float(resolved_finish["lng"]), 5),
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return f"route-optimize:{digest}"


def get_cached_route(resolved_start: dict, resolved_finish: dict) -> dict | None:
    if not settings.ROUTE_CACHE_ENABLED:
        return None
    return cache.get(build_route_cache_key(resolved_start, resolved_finish))


def set_cached_route(resolved_start: dict, resolved_finish: dict, payload: dict) -> None:
    if not settings.ROUTE_CACHE_ENABLED:
        return
    cache.set(
        build_route_cache_key(resolved_start, resolved_finish),
        payload,
        timeout=settings.ROUTE_CACHE_TTL_SECONDS,
    )
