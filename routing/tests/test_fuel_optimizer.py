from decimal import Decimal

from django.test import SimpleTestCase

from routing.services.fuel_optimizer import FuelOptimizationError, optimize_fuel_stops
from routing.services.station_selector import RouteStation
from stations.models import FuelStation


def _station(opis_id: int, price: float, miles: float) -> RouteStation:
    return RouteStation(
        station=FuelStation(
            opis_id=opis_id,
            name=f"Station {opis_id}",
            address="I-10",
            city="Test",
            state="TX",
            retail_price=Decimal(str(price)),
            latitude=30.0 + miles * 0.01,
            longitude=-95.0,
            geocoded=True,
        ),
        distance_from_start_miles=miles,
        distance_from_route_miles=1.0,
    )


class FuelOptimizerTests(SimpleTestCase):
    def test_short_trip_needs_no_fuel_stops(self):
        result = optimize_fuel_stops(
            route_distance_miles=400,
            candidates=[_station(1, 3.50, 200)],
        )
        self.assertEqual(result.fuel_stops, [])
        self.assertEqual(result.total_fuel_cost, 0.0)

    def test_long_trip_picks_cheapest_station_in_reach(self):
        candidates = [
            _station(1, 4.00, 300),
            _station(2, 3.00, 310),
            _station(3, 3.50, 800),
        ]
        result = optimize_fuel_stops(
            route_distance_miles=900,
            candidates=candidates,
        )
        self.assertGreaterEqual(len(result.fuel_stops), 1)
        self.assertEqual(result.fuel_stops[0].opis_id, 2)
        self.assertEqual(result.fuel_stops[0].retail_price, 3.00)

    def test_no_stations_in_range_raises(self):
        candidates = [_station(1, 3.00, 600)]
        with self.assertRaises(FuelOptimizationError):
            optimize_fuel_stops(
                route_distance_miles=900,
                candidates=candidates,
            )
