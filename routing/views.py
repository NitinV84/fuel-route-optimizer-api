from __future__ import annotations

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from routing.serializers import RouteRequestSerializer
from routing.services.fuel_optimizer import (
    FuelOptimizationError,
    optimize_fuel_stops,
    plan_to_dict,
)
from routing.services.geocoder import GeocodeError, geocode_place
from routing.services.route_client import OsrmRouteClient, RouteClientError
from routing.services.station_selector import find_stations_along_route


class HealthView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return Response({"status": "ok", "service": "fuel-route-optimizer-api"})


class RouteOptimizeView(APIView):
    """
    POST /api/route/

    Returns route geometry, optimal fuel stops, and total fuel cost.
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = RouteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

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
                    resolved[key] = {
                        "lat": geo.latitude,
                        "lng": geo.longitude,
                        "label": geo.display_name,
                    }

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

            return Response(
                {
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
                        "geometry": route.geometry,
                        "map_url": map_url,
                    },
                    "meta": {
                        "external_api_calls": external_calls,
                        "routing_provider": "OSRM",
                        "corridor_miles": settings.ROUTE_CORRIDOR_MILES,
                    },
                }
            )
        except GeocodeError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RouteClientError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except FuelOptimizationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
