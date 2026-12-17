import importlib.util
import tempfile
from pathlib import Path
import subprocess
import json
import sys
import unittest
import numpy as np
from facade.decision import survey
from facade.benchmark import scene
from facade.reconcile import assign
from facade.bim import export


class Integration(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("scipy"), "requires vision")
    def test_unique_matching(self):
        self.assertEqual(
            assign(np.array([[0.95, 0.51], [0.6, 0.0]]), 0.5), {0: 1, 1: 0}
        )
        self.assertEqual(assign(np.zeros((2, 2)), 0.5), {})

    def test_sparse_disk_pool(self):
        c, cost, obs, _ = scene(5)
        expected = survey(c, cost, obs.__getitem__, 10, "terminal", 5000)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            np.savez(p / "design.npz", channel=c, cost=cost)
            for t in expected["trace"]:
                v = t["view"]
                np.save(p / f"{v}.npy", obs[v])
            subprocess.run(
                [sys.executable, "-m", "facade", "replay", d, str(p / "out")],
                check=True,
            )
            self.assertEqual(
                json.loads((p / "out/decision.json").read_text()), expected
            )

    @unittest.skipUnless(importlib.util.find_spec("ifcopenshell"), "requires bim")
    def test_ifc(self):
        import ifcopenshell

        channel = np.repeat(np.eye(4)[None, None], 5, axis=1)
        channel[0, -1] = 0.25
        r = survey(channel, [1], lambda _: np.array([0, 1, 2, 3, -1]), 1, "random")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "example.ifc"
            export(r, path)
            f = ifcopenshell.open(str(path))
            for kind, n in [
                ("IfcWindow", 4),
                ("IfcRelVoidsElement", 4),
                ("IfcBuildingElementProxy", 1),
                ("IfcWall", 4),
            ]:
                self.assertEqual(len(f.by_type(kind)), n)
