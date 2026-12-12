"""Test GWO dengan dummy objective function."""

import unittest

from gwo import DEFAULT_CONSTRAINTS, GWO, GWOConfig, optimize, repair


def dummy_objective(target):
    return lambda g: sum((a - b) ** 2 for a, b in zip(g, target))


class GWOTest(unittest.TestCase):
    def assertFeasible(self, g):
        c = DEFAULT_CONSTRAINTS
        self.assertEqual(len(g), c["n_phases"])
        for x in g:
            self.assertGreaterEqual(x, c["g_min"] - 1e-9)
            self.assertLessEqual(x, c["g_max"] + 1e-9)
        self.assertLessEqual(sum(g) + c["lost_time"], c["cycle_max"] + 1e-9)

    def test_finds_known_optimum(self):
        target = [20, 35, 15, 40]
        for seed in range(5):
            solution = GWO(dummy_objective(target), seed=seed)
            for got, want in zip(solution, target):
                self.assertAlmostEqual(got, want, delta=1)

    def test_respects_constraints_when_optimum_is_outside(self):
        for target in ([90, 90, 90, 90], [0, 0, 0, 0], [60, 60, 60, 0]):
            self.assertFeasible(GWO(dummy_objective(target), seed=1))

    def test_repair_is_feasible(self):
        self.assertFeasible(repair([100, -5, 80, 70], DEFAULT_CONSTRAINTS))

    def test_same_seed_same_result(self):
        objective = dummy_objective([25, 25, 25, 25])
        self.assertEqual(GWO(objective, seed=7), GWO(objective, seed=7))

    def test_alpha_never_gets_worse(self):
        history = optimize(dummy_objective([30, 20, 30, 20]), seed=3).history
        self.assertEqual(history, sorted(history, reverse=True))

    def test_impossible_constraints_raise(self):
        with self.assertRaises(ValueError):
            GWO(dummy_objective([1, 1, 1, 1]), {"cycle_max": 40})

    def test_too_few_wolves_raise(self):
        with self.assertRaises(ValueError):
            GWO(dummy_objective([20, 20, 20, 20]), config=GWOConfig(n_wolves=2))


if __name__ == "__main__":
    unittest.main()
