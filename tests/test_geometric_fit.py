import importlib.util
import tempfile
from pathlib import Path
import unittest
import numpy as np


@unittest.skipUnless(
    all(importlib.util.find_spec(m) for m in ("cv2", "laspy")), "geometry extra"
)
class GeometricFit(unittest.TestCase):
    def test_sparse_plurality(self):
        from facade.geometry import window_pixels

        rng = np.random.default_rng(24)
        for labels in [
            rng.integers(0, 9, 1000, dtype=np.uint8),
            np.full(1000, 3, dtype=np.uint8),
        ]:
            cells = rng.integers(0, 98, 1000)
            np.testing.assert_array_equal(
                window_pixels(cells, labels, (10, 10)),
                window_pixels(cells, labels, (10, 10), False),
            )
        np.testing.assert_array_equal(
            window_pixels(np.array([0, 0, 1, 1]), np.array([2, 3, 3, 4]), (1, 3)),
            [[0, 1, 0]],
        )

    def test_geometry_and_repeat_gate(self):
        from facade.geometry import fit, repeat_edges, save_obj

        mask = np.zeros((40, 70), np.uint8)
        mask[5:30, 10:52] = 1
        mask[20, 52:66] = 1
        np.testing.assert_array_equal(fit(mask, 1), [[10, 5, 52, 30]])
        b = np.array([[1.0, 0.0, 4.0, 3.0], [1.0, 5.0, 9.0, 8.0]])
        result = repeat_edges(b, [[1.2, 4.2]], 0.25)
        np.testing.assert_allclose(result, [[1.2, 0, 4.2, 3], b[1]])
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "wall.obj"
            save_obj(file, result, [10, 10])
            lines = file.read_text().splitlines()
            vertices = []
            area = 0.0
            group = None
            for line in lines:
                if line.startswith("o "):
                    group = line[2:]
                if line.startswith("v "):
                    vertices.append(np.array(line.split()[1:], float)[[0, 2]])
                if line.startswith("f ") and group == "Wall":
                    ring = np.array([vertices[int(t) - 1] for t in line.split()[1:]])
                    u, v = ring.T
                    area += abs(u @ np.roll(v, 1) - v @ np.roll(u, 1)) / 2
            self.assertAlmostEqual(area, 100 - 9 - 24)
