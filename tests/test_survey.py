import unittest
import numpy as np
from facade.decision import METHODS, survey, gains, PRIOR, LOSS
from facade.benchmark import scene, calibrate


class SurveyTests(unittest.TestCase):
    def test_exact_gain(self):
        risk, _ = gains(PRIOR[None], np.eye(4)[None, None])
        self.assertAlmostEqual(float(risk[0]), 1.0)

    def test_no_evidence(self):
        r = survey(np.full((1, 1, 4, 4), 0.25), [1], lambda _: self.fail(), 1, "stop")
        self.assertEqual(r["action"], [4])
        self.assertEqual(r["reason"], "one_step_value")

    def test_budget_and_hidden_evidence(self):
        c, cost, y, _ = scene(12)
        for m in METHODS:
            r = survey(c, cost, y.__getitem__, 7, m)
            ids = [t["view"] for t in r["trace"]]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertLessEqual(sum(cost[i] for i in ids), 7)
            # Replacing every unselected file with a missing file changes nothing.
            revealed = {i: y[i] for i in ids}
            self.assertEqual(r, survey(c, cost, revealed.__getitem__, 7, m))
            np.testing.assert_allclose(np.sum(r["posterior"], axis=1), 1)

    def test_bias_floor(self):
        lens = np.tile(np.eye(4), (5, 1, 1, 1))
        y = lambda _: np.zeros(1, int)
        naive = survey(lens, np.ones(5), y, 5, "entropy")
        corr = survey(lens, np.ones(5), y, 5, "entropy", bias=0.15)
        self.assertEqual(naive["action"], [0])
        self.assertEqual(corr["action"], [4])
        self.assertLess(corr["posterior"][0][0], 0.9)

    def test_invalid_inputs(self):
        c, cost, y, _ = scene(2)
        with self.assertRaises(ValueError):
            survey(c, cost, lambda _: np.full(24, -1), 8, "random")
        with self.assertRaises(ValueError):
            survey(c * 2, cost, y.__getitem__, 8, "risk")
        with self.assertRaises(ValueError):
            survey(c, cost, y.__getitem__, 8, "risk", loss=LOSS * 0)

    def test_calibration(self):
        self.assertLess(abs(calibrate(100) - 0.15), 0.05)
