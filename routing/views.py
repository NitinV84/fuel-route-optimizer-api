from __future__ import annotations

import logging

from django.conf import settings
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from routing.serializers import RouteRequestSerializer
from routing.services.fuel_optimizer import (
    FuelOptimizationError,
    optimize_fuel_stops,
    plan_to_dict,
)
from routing.services.geocoder import GeocodeError, geocode_place
from routing.services.geometry_utils import build_response_geometry
from routing.services.route_cache import get_cached_route, set_cached_route
from routing.services.route_client import OsrmRouteClient, RouteClientError
from routing.services.station_selector import find_stations_along_route
from routing.validators import are_same_location, validate_usa_coordinates
from stations.models import FuelStation

logger = logging.getLogger(__name__)


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="Health check",
        responses={
            200: inline_serializer(
                name="HealthResponse",
                fields={
                    "status": serializers.CharField(),
                    "service": serializers.CharField(),
                    "geocoded_stations": serializers.IntegerField(),
                },
            )
        },
    )
    def get(self, request):
        geocoded_count = FuelStation.objects.filter(geocoded=True).count()
        return Response(
            {
                "status": "ok",
                "service": "fuel-route-optimizer-api",
                "geocoded_stations": geocoded_count,
            }
        )


class RouteOptimizeView(APIView):
    """
    POST /api/route/

    Returns route geometry, optimal fuel stops, and total fuel cost.
    """

    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="Optimize fuel stops along a US route",
        description=(
            "Accepts start/finish as addresses or lat/lng. "
            "Prefer coordinates to limit external API calls to a single OSRM request. "
            "Identical requests are served from cache when enabled."
        ),
        request=RouteRequestSerializer,
        responses={200: dict, 400: dict, 422: dict, 502: dict, 503: dict},
    )
    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if not FuelStation.objects.filter(geocoded=True).exists():
            return Response(
                {
                    "detail": (
                        "No geocoded fuel stations available. "
                        "Run: python manage.py load_station_coordinates"
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        external_calls = 0
        resolved = {}

        try:
            for key in ("start", "finish"):
                point = data[key]
                if point["type"] == "coords":
                    resolved[key] = {
                        "lat": point["lat"],
                        "lng": point["lng"],
                        "label": f"{point['lat']},{point['lng']}",
                    }
                else:
                    geo = geocode_place(point["query"])
                    external_calls += 1
                    usa_error = validate_usa_coordinates(
                        geo.latitude, geo.longitude, key
                    )
                    if usa_error:
                        return Response(
                            {"detail": usa_error},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    resolved[key] = {
                        "lat": geo.latitude,
                        "lng": geo.longitude,
                        "label": geo.display_name,
                    }

            if are_same_location(
                resolved["start"]["lat"],
                resolved["start"]["lng"],
                resolved["finish"]["lat"],
                resolved["finish"]["lng"],
            ):
                return Response(
                    {"detail": "Start and finish cannot be the same location."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            cached = get_cached_route(resolved["start"], resolved["finish"])
            if cached is not None:
                payload = dict(cached)
                meta = dict(payload.get("meta", {}))
                meta["cache_hit"] = True
                payload["meta"] = meta
                return Response(payload)

            client = OsrmRouteClient()
            route = client.get_route(
                resolved["start"]["lat"],
                resolved["start"]["lng"],
                resolved["finish"]["lat"],
                resolved["finish"]["lng"],
            )
            external_calls += 1

            candidates = find_stations_along_route(route.coordinates)
            plan = optimize_fuel_stops(route.distance_miles, candidates)
            plan_payload = plan_to_dict(plan)

            map_url = (
                "https://www.openstreetmap.org/directions?"
                f"engine=fossgis_osrm_car&route="
                f"{resolved['start']['lat']}%2C{resolved['start']['lng']}"
                f"%3B{resolved['finish']['lat']}%2C{resolved['finish']['lng']}"
            )

            response_geometry = build_response_geometry(
                route.coordinates,
                max_points=settings.ROUTE_GEOMETRY_MAX_POINTS,
            )

            payload = {
                "start": resolved["start"],
                "finish": resolved["finish"],
                "distance_miles": round(route.distance_miles, 2),
                "duration_seconds": round(route.duration_seconds, 1),
                "mpg": settings.VEHICLE_MPG,
                "max_range_miles": settings.VEHICLE_MAX_RANGE_MILES,
                "candidate_stations_considered": len(candidates),
                "total_fuel_cost": plan_payload["total_fuel_cost"],
                "total_gallons": plan_payload["total_gallons"],
                "fuel_stops": plan_payload["fuel_stops"],
                "assumptions": plan_payload["assumptions"],
                "route": {
                    "map_url": map_url,
                    "geometry": response_geometry,
                    "geometry_simplified": True,
                    "geometry_point_count": len(response_geometry["coordinates"]),
                    "geometry_point_count_raw": len(route.coordinates),
                },
                "meta": {
                    "external_api_calls": external_calls,
                    "routing_provider": "OSRM",
                    "corridor_miles": settings.ROUTE_CORRIDOR_MILES,
                    "cache_hit": False,
                },
            }
            set_cached_route(resolved["start"], resolved["finish"], payload)
            return Response(payload)
        except GeocodeError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RouteClientError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except FuelOptimizationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except Exception:
            logger.exception("Unexpected error in RouteOptimizeView")
            return Response(
                {"detail": "An unexpected error occurred. Please try again later."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
