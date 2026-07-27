"""
Cost-effective fuel stop planner.

Assumptions (document in README):
- Vehicle starts with a full tank
- Max range = 500 miles
- Fuel economy = 10 mpg  => tank capacity = 50 gallons
- At each chosen stop we fill the tank (simple, explainable greedy strategy)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from django.conf import settings

from routing.services.station_selector import RouteStation


@dataclass
class FuelStopPlan:
    opis_id: int
    name: str
    address: str
    city: str
    state: str
    latitude: float
    longitude: float
    retail_price: float
    distance_from_start_miles: float
    gallons: float
    cost: float


@dataclass
class FuelPlanResult:
    fuel_stops: list[FuelStopPlan]
    total_fuel_cost: float
    total_gallons: float
    assumptions: dict


class FuelOptimizationError(Exception):
    """Raised when the trip cannot be completed with available stations."""


def optimize_fuel_stops(
    route_distance_miles: float,
    candidates: list[RouteStation],
    max_range_miles: float | None = None,
    mpg: float | None = None,
) -> FuelPlanResult:
    max_range = float(max_range_miles or settings.VEHICLE_MAX_RANGE_MILES)
    mpg_value = float(mpg or settings.VEHICLE_MPG)
    tank_gallons = max_range / mpg_value

    assumptions = {
        "starts_with_full_tank": True,
        "max_range_miles": max_range,
        "mpg": mpg_value,
        "tank_gallons": tank_gallons,
        "strategy": "greedy_cheapest_in_reach_full_tank",
    }

    if route_distance_miles <= max_range:
        gallons_used = route_distance_miles / mpg_value
        return FuelPlanResult(
            fuel_stops=[],
            total_fuel_cost=0.0,
            total_gallons=round(gallons_used, 2),
            assumptions={
                **assumptions,
                "note": "Destination reachable on initial tank; no fuel stops required.",
                "fuel_consumed_gallons_not_purchased": round(gallons_used, 2),
            },
        )

    position = 0.0
    fuel_range_left = max_range
    stops: list[FuelStopPlan] = []
    total_cost = 0.0
    total_gallons = 0.0

    stations = sorted(candidates, key=lambda s: s.distance_from_start_miles)

    safety = 0
    while position + fuel_range_left < route_distance_miles:
        safety += 1
        if safety > 10_000:
            raise FuelOptimizationError("Fuel planning loop exceeded safety limit")

        reach = position + fuel_range_left
        in_reach = [
            s
            for s in stations
            if s.distance_from_start_miles > position
            and s.distance_from_start_miles <= reach
        ]

        if not in_reach:
            raise FuelOptimizationError(
                f"Cannot reach further fuel stops from mile {position:.1f} "
                f"(reach={reach:.1f}). Need more geocoded stations near the route."
            )

        chosen = min(
            in_reach,
            key=lambda s: (float(s.station.retail_price), -s.distance_from_start_miles),
        )

        miles_to_stop = chosen.distance_from_start_miles - position
        fuel_range_left -= miles_to_stop
        gallons_needed = (max_range - fuel_range_left) / mpg_value
        price = float(chosen.station.retail_price)
        cost = gallons_needed * price

        stop = FuelStopPlan(
            opis_id=chosen.station.opis_id,
            name=chosen.station.name,
            address=chosen.station.address,
            city=chosen.station.city,
            state=chosen.station.state,
            latitude=chosen.station.latitude,
            longitude=chosen.station.longitude,
            retail_price=price,
            distance_from_start_miles=round(chosen.distance_from_start_miles, 2),
            gallons=round(gallons_needed, 2),
            cost=round(cost, 2),
        )
        stops.append(stop)
        total_cost += cost
        total_gallons += gallons_needed

        position = chosen.distance_from_start_miles
        fuel_range_left = max_range

        stations = [s for s in stations if s.distance_from_start_miles > position]

    return FuelPlanResult(
        fuel_stops=stops,
        total_fuel_cost=round(total_cost, 2),
        total_gallons=round(total_gallons, 2),
        assumptions=assumptions,
    )


def plan_to_dict(result: FuelPlanResult) -> dict:
    return {
        "fuel_stops": [asdict(stop) for stop in result.fuel_stops],
        "total_fuel_cost": result.total_fuel_cost,
        "total_gallons": result.total_gallons,
        "assumptions": result.assumptions,
    }
