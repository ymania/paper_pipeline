"""Conditional stress test at the boundary-estimation stage, after point segmentation."""

import argparse
import json
from pathlib import Path
import numpy as np
from .geometry import repeat_edges


def stress(e):
    rows = [r for r in e["rows"] if r["split"] == "test"]
    b = np.asarray([r["median_cal"] for r in rows])
    gt = np.asarray([r["ref"] for r in rows])
    output = []
    for shift in (0, 0.25, 0.5, 1.0, 2.0):
        # Shift measured and reference right edge together, preserving pre-template residual.
        target = gt.copy()
        target[:, 2] += shift
        proposals = b.copy()
        proposals[:, 2] += shift
        valid = target[:, 2] <= e["extent"][0]
        fitted = repeat_edges(proposals, e["templates"], 0.25)

        def err(a):
            return float(np.abs(a[valid, 2] - target[valid, 2]).mean())

        output.append(
            dict(
                right_edge_shift=shift,
                n=int(valid.sum()),
                local_mae=err(proposals),
                template_mae=err(fitted),
                snapped=int(
                    ((np.abs(fitted[:, 2] - proposals[:, 2]) > 1e-8) & valid).sum()
                ),
            )
        )
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment", type=Path)
    a = p.parse_args()
    print(json.dumps(stress(json.loads(a.experiment.read_text())), indent=2))
