import importlib.util
import unittest
import numpy as np


@unittest.skipUnless(
    all(importlib.util.find_spec(x) for x in ["shapely", "laspy", "cv2"]),
    "geometry extra",
)
class TransferEvaluation(unittest.TestCase):
    def test_counts_duplicates_missing_and_empty(self):
        from shapely.geometry import box
        from facade.external import score

        wall = box(0, 0, 10, 10)
        gt = [box(1, 1, 2, 2), box(3, 3, 4, 4)]
        pred = np.array([[1, 1, 2, 2], [1, 1, 2, 2], [6, 6, 7, 7]])
        a = score(pred, gt, wall)
        self.assertEqual((a["tp"], a["fp"], a["fn"]), (1, 2, 1))
        self.assertAlmostEqual(a["iou"], 1 / 3)
        b = score(np.empty((0, 4)), gt, wall)
        self.assertEqual((b["iou"], b["fn"], b["edge_mae"]), (0, 2, None))
        self.assertIsNone(score(np.empty((0, 4)), [], wall)["iou"])
