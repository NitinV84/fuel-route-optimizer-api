from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from routing.services.route_client import RouteResult
from stations.models import FuelStation


@override_settings(ROUTE_CACHE_ENABLED=False)
class RouteApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.url = reverse("route-optimize")

    def test_missing_start_returns_400(self):
        response = self.client.post(self.url, {"finish": {"lat": 32.77, "lng": -96.79}}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_coordinate_type_returns_400(self):
        response = self.client.post(
            self.url,
            {"start": 123, "finish": {"lat": 32.77, "lng": -96.79}},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_usa_coordinates_return_400(self):
        response = self.client.post(
            self.url,
            {
                "start": {"lat": 51.5074, "lng": -0.1278},
                "finish": {"lat": 32.7767, "lng": -96.7970},
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("USA", str(response.data))

    def test_same_start_and_finish_returns_400(self):
        point = {"lat": 41.8781, "lng": -87.6298}
        response = self.client.post(
            self.url,
            {"start": point, "finish": point},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_no_geocoded_stations_returns_503(self):
        response = self.client.post(
            self.url,
            {
                "start": {"lat": 41.8781, "lng": -87.6298},
                "finish": {"lat": 32.7767, "lng": -96.7970},
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("load_station_coordinates", response.data["detail"])

    @patch("routing.views.OsrmRouteClient.get_route")
    def test_successful_route_with_geocoded_stations(self, mock_get_route):
        FuelStation.objects.create(
            opis_id=100,
            name="Cheap Stop",
            address="I-55",
            city="Springfield",
            state="IL",
            retail_price=Decimal("3.00"),
            latitude=39.78,
            longitude=-89.65,
            geocoded=True,
        )
        mock_get_route.return_value = RouteResult(
            distance_miles=300.0,
            duration_seconds=18000.0,
            geometry={"type": "LineString", "coordinates": [[-89.65, 39.78], [-96.79, 32.77]]},
            coordinates=[(-89.65, 39.78), (-96.79, 32.77)],
        )

        response = self.client.post(
            self.url,
            {
                "start": {"lat": 41.8781, "lng": -87.6298},
                "finish": {"lat": 32.7767, "lng": -96.7970},
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("route", response.data)
        self.assertIn("total_fuel_cost", response.data)
        self.assertEqual(response.data["distance_miles"], 300.0)

    @patch("routing.views.OsrmRouteClient.get_route", side_effect=Exception("boom"))
    def test_unexpected_error_returns_500(self, _mock_get_route):
        FuelStation.objects.create(
            opis_id=101,
            name="Stop",
            address="I-10",
            city="Austin",
            state="TX",
            retail_price=Decimal("3.50"),
            latitude=30.27,
            longitude=-97.74,
            geocoded=True,
        )
        response = self.client.post(
            self.url,
            {
                "start": {"lat": 41.8781, "lng": -87.6298},
                "finish": {"lat": 32.7767, "lng": -96.7970},
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(response.data["detail"], "An unexpected error occurred. Please try again later.")
