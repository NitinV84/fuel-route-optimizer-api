from django.test import SimpleTestCase

from routing.validators import are_same_location, is_in_usa, validate_usa_coordinates


class UsaValidatorTests(SimpleTestCase):
    def test_chicago_is_in_usa(self):
        self.assertTrue(is_in_usa(41.8781, -87.6298))

    def test_london_is_not_in_usa(self):
        self.assertFalse(is_in_usa(51.5074, -0.1278))

    def test_validate_usa_returns_message_for_non_usa(self):
        msg = validate_usa_coordinates(51.5074, -0.1278, "start")
        self.assertIn("start", msg)
        self.assertIn("USA", msg)

    def test_same_location_within_threshold(self):
        self.assertTrue(are_same_location(41.0, -87.0, 41.0, -87.0))

    def test_different_locations(self):
        self.assertFalse(are_same_location(41.8781, -87.6298, 32.7767, -96.7970))
