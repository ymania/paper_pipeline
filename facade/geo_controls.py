"""Equal-information estimator comparison within one repeated facade."""

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
from .geometry import bay_templates, calibrate, corrected, repeat_edges


def levels(boxes):
    """Group candidates by overlap of their vertical intervals."""
    groups = []
    top = -np.inf
    for i in np.argsort(boxes[:, 1], kind="stable"):
        if boxes[i, 1] >= top:
            groups.append([])
            top = -np.inf
        groups[-1].append(int(i))
        top = max(top, boxes[i, 3])
    return groups


def compare(exp):
    rows = exp["rows"]
    target = np.array([r["ref"] for r in rows])
    proposals = {k: np.array([r[k] for r in rows]) for k in ("baseline", "median")}
    groups = levels(proposals["median"])
    if len(groups) != 9 or any(len(g) != 4 for g in groups):
        raise ValueError("Expected nine distinct bands of four candidates")

    def estimate(calibration):
        train = np.zeros(len(rows), bool)
        train[calibration] = True
        templates = bay_templates(target[train], 0.25)
        test = ~train
        scores = {}
        for k, b in proposals.items():
            off = calibrate(b[train], target[train])
            local = corrected(b, off, exp["extent"])
            adjusted = repeat_edges(local, templates, 0.25)
            for label, pred in (("raw", b), ("offset", local), ("column", adjusted)):
                scores[k + "_" + label] = float(
                    np.abs(pred[test] - target[test]).mean()
                )
        return scores

    primary = estimate([i for i, r in enumerate(rows) if r["split"] == "cal"])
    if not np.isclose(primary["median_column"], exp["metrics"]["repeat"]["edge_mae"]):
        raise ValueError("Published model did not reproduce")
    runs = []
    for bands in itertools.combinations(range(9), 3):
        scores = estimate([i for b in bands for i in groups[b]])
        runs.append(
            dict(
                calibration_bands=[b + 1 for b in bands],
                scores=scores,
                ratio=scores["baseline_column"] / scores["median_column"],
            )
        )
    return dict(
        primary=primary,
        ratios_percentiles=np.percentile(
            [r["ratio"] for r in runs], [0, 50, 100]
        ).tolist(),
        improved=sum(r["ratio"] > 1 for r in runs),
        threefold=sum(r["ratio"] >= 3 for r in runs),
        splits=runs,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with a.out.open("x", encoding="utf8") as file:
        json.dump(compare(json.loads(a.experiment.read_text())), file, indent=2)
