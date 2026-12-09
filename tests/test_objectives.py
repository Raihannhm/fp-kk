"""Test P4 dengan dummy data, dan integrasi PSO + objective (Tahap 2)."""

import math
import unittest

from objectives import (
    OBJECTIVES,
    alpha_sigmoid,
    hcm_delay,
    objective_ttt,
    phase_delays,
    shannon_entropy,
)
from pso import PSO, optimize

# Format README bagian 4A
README_DATA = {
    "delay": [10, 15, 20, 12],
    "queue": [5, 8, 12, 6],
    "travel_time": [30, 35, 40, 32],
    "vehicle_count": [10, 12, 9, 11],
    "saturation": 0.65,
}
BALANCED = {"arrival_flow": [400, 400, 400, 400], "saturation": 0.4}
UNBALANCED = {"arrival_flow": [800, 200, 600, 150], "saturation": 0.6}


class EntropyTest(unittest.TestCase):
    def test_equal_delay_is_maximum(self):
        self.assertAlmostEqual(shannon_entropy([30, 30, 30, 30]), math.log(4))

    def test_unequal_delay_is_lower(self):
        self.assertLess(shannon_entropy([100, 10, 10, 10]), shannon_entropy([40, 30, 30, 30]))

    def test_zero_delay_does_not_crash(self):
        self.assertAlmostEqual(shannon_entropy([0, 0, 0, 0]), math.log(4))
        self.assertEqual(shannon_entropy([5, 0, 0, 0]), 0)


class DelayModelTest(unittest.TestCase):
    def test_delay_grows_with_flow(self):
        values = [hcm_delay(q, 30, 132, 1) for q in (50, 200, 400, 500, 700)]
        self.assertEqual(values, sorted(values))

    def test_more_green_less_delay_for_that_phase(self):
        short = phase_delays(BALANCED, [20, 30, 30, 30])[0][0]
        long = phase_delays(BALANCED, [40, 30, 30, 30])[0][0]
        self.assertLess(long, short)

    def test_alpha_matches_proposal(self):
        self.assertAlmostEqual(alpha_sigmoid(0.30), 0.32, places=2)
        self.assertAlmostEqual(alpha_sigmoid(0.90), 1.36, places=2)


class IntegrationTest(unittest.TestCase):
    def test_all_objectives_accept_readme_format(self):
        for name, fn in OBJECTIVES.items():
            with self.subTest(name):
                self.assertTrue(math.isfinite(fn(README_DATA, [30, 30, 30, 30])))

    def test_pso_beats_fixed_time_on_every_objective(self):
        for name, fn in OBJECTIVES.items():
            with self.subTest(name):
                best = optimize(lambda g: fn(UNBALANCED, g), seed=1)
                self.assertLess(best.fitness, fn(UNBALANCED, [30, 30, 30, 30]))

    def test_ttt_gives_busy_approach_more_green(self):
        north, east, south, west = PSO(lambda g: objective_ttt(UNBALANCED, g), seed=1)
        self.assertGreater(north, east)
        self.assertGreater(south, west)

    def test_shannon_equalizes_delay(self):
        green = PSO(lambda g: OBJECTIVES["shannon"](UNBALANCED, g), seed=1)
        delays = phase_delays(UNBALANCED, green)[0]
        self.assertGreater(shannon_entropy(delays), 0.995 * math.log(4))


if __name__ == "__main__":
    unittest.main()
