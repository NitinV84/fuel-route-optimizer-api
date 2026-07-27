from django.test import SimpleTestCase

from routing.services.geometry_utils import build_response_geometry, simplify_coordinates


class GeometrySimplifyTests(SimpleTestCase):
    def test_short_polyline_unchanged(self):
        coords = [(0.0, 0.0), (1.0, 1.0), (2.0, 0.0)]
        result = simplify_coordinates(coords, max_points=200)
        self.assertEqual(len(result), 3)

    def test_long_polyline_is_capped(self):
        coords = [(float(i), float(i % 3)) for i in range(5000)]
        result = simplify_coordinates(coords, max_points=200)
        self.assertLessEqual(len(result), 200)
        self.assertEqual(result[0], [0.0, 0.0])
        self.assertEqual(result[-1], [4999.0, 4999 % 3])

    def test_build_response_geometry_shape(self):
        coords = [(float(i), 0.0) for i in range(1000)]
        geometry = build_response_geometry(coords, max_points=100)
        self.assertEqual(geometry["type"], "LineString")
        self.assertLessEqual(len(geometry["coordinates"]), 100)
