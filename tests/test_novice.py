import json
import unittest
from pathlib import Path

from facade.novice import generate, render
from facade.novice_score import score


class NoviceReviewTest(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.bank, self.stats = generate(root / "docs/transfer-results")
        self.assertEqual(self.bank, json.loads((root / "facade/novice-bank.json").read_text()))

    def test_reproducible_geometry_and_disjoint_transfer(self):
        self.assertEqual(sum(s["above_mm"]["30"] for s in self.stats), 115)
        self.assertEqual(sum(s["windows"] for s in self.stats), 174)
        self.assertEqual({r["building"] for r in self.bank["practice"]}, {0})
        self.assertEqual({r["building"] for r in self.bank["test"]}, {2, 7})
        self.assertNotIn('"__NOVICE_PAYLOAD__"', render())

    def test_blind_scoring_requires_correct_values(self):
        rows = self.bank["practice"] + self.bank["test"]
        acts = ["keep", "revise", "defer", "revise", "defer", "keep", "defer", "revise", "keep"]
        answers = [dict(id=r["id"], action=a, dimensions_mm=r["evidence"] if a=="revise" else None,
                        time_ms=100, correct=False) for r,a in zip(rows,acts)]
        log = dict(version=self.bank["version"], run="a"*32, arm="card", complete=True, answers=answers)
        self.assertTrue(score(log,self.bank)["passed"])
        answers[3]["dimensions_mm"] = [1, 1]
        self.assertFalse(score(log,self.bank)["passed"])
        answers[4]["action"] = "keep"
        result = score(log,self.bank)
        self.assertEqual((result["correct_of_six"],result["unsupported_release"]), (4,1))
        log["complete"] = False
        log["answers"] = answers[:4]
        self.assertEqual(score(log,self.bank)["attempted"], 1)
