import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist


def align(anchor, other):
    if len(anchor) != len(other):
        raise ValueError("Both estimators must cover the same candidates")
    centers = lambda boxes: (boxes[:, :2] + boxes[:, 2:]) / 2
    _, order = linear_sum_assignment(cdist(centers(anchor), centers(other)))
    return other[order]


def fuse(first, second):
    if not len(first) and not len(second):
        return np.empty((0, 4))
    return (first + align(first, second)) / 2


def refine(first, second, radius=0.5):
    if not len(first):
        return np.empty((0, 4))
    fused = fuse(first, second)
    result = fused.copy()
    for index, rect in enumerate(fused):
        for axis in (0, 1):
            sides = [axis, axis + 2]
            neighbors = fused[np.max(np.abs(fused[:, sides] - rect[sides]), axis=1) <= radius]
            if len(neighbors) >= 3:
                result[index, sides] = (rect[sides] + np.median(neighbors[:, sides], axis=0)) / 2
    return result


def evaluate(directory):
    totals = []
    for path in sorted(directory.glob("building-*.json")):
        data = json.loads(path.read_text())
        first, second = [np.asarray(data["boxes"][key]).reshape(-1, 4) for key in ("baseline_source", "median_source")]
        predicted = refine(first, second)
        if not len(first):
            print(path.stem, "empty")
            continue
        truth = align(first, np.asarray(data["reference"]))
        methods = [first, align(first, second), fuse(first, second), predicted]
        errors = [np.abs(boxes-truth).mean() for boxes in methods]
        totals.append(errors)
        print(path.stem, len(first), np.round(errors, 5))
    print("macro", np.round(np.mean(totals, axis=0), 5))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    evaluate(parser.parse_args().directory)
