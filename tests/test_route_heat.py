from collections import Counter
import unittest

from scripts.route_heat import passes


class RouteHeatTest(unittest.TestCase):
    def test_pause_and_boundary_drift(self):
        path = [(0, 0), (0, 0), (0, 1), (1, 1), (0, 0)]
        self.assertEqual(Counter(passes(path))[0, 0], 1)

    def test_repeated_passes_in_one_outing(self):
        path = [(0, 0), (1, 0), (2, 0), (1, 0), (0, 0)]
        self.assertEqual(Counter(passes(path))[0, 0], 2)
        self.assertEqual(Counter(passes(path))[2, 0], 1)
