import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("lightgbm"), "Install the lightgbm extra")
class RiskWindows(unittest.TestCase):
    def test_first_event_and_missing_followup(self):
        from lightgbm_example import windows

        for times, levels, expected in (
            ([0, 1800], [90, 100], 1),
            ([0, 600, 1200], [90, 10, 100], 0),
            ([0, 1801], [90, 100], 0),
            ([0, 600], [90, 90], None),
        ):
            _, _, y = windows(times, levels, [], 0, 2700)
            if expected is None:
                self.assertTrue(y[0] != y[0])
            else:
                self.assertEqual(y[0], expected)

    def test_features_ignore_future_changes(self):
        import numpy as np
        from lightgbm_example import windows

        initial = [(0, [0] * 7, [0] * 7)]
        later = initial + [(1, [600] * 7, [700] * 7)]
        _, before, _ = windows([0, 600], [80, 90], initial, 0, 2700)
        _, after, _ = windows([0, 600], [80, 100], later, 0, 2700)
        np.testing.assert_array_equal(before, after)
        self.assertEqual(before[0, -1], 1)
