import argparse
import json
import math
from pathlib import Path

from .novice import TOLERANCE, cases, dimensions, discrepancy


def at_budget(ranked, fraction):
    count = len(ranked)
    if not count:
        return dict(budget=0, expected_hits=0, random_hits=0)
    k = math.ceil(fraction * count)
    cut = sorted((gap for gap, _ in ranked), reverse=True)[k - 1]
    above = [error for gap, error in ranked if gap > cut]
    tied = [error for gap, error in ranked if gap == cut]
    expected = sum(above) + (k-len(above)) * sum(tied)/len(tied)
    return dict(budget=k, expected_hits=expected,
                random_hits=k*sum(error for _, error in ranked)/count)


def audit(directory):
    results = []
    for bid in (0, 2, 3, 7):
        d = json.loads((directory / f"building-{bid}.json").read_text())
        other = d["boxes"]["median_source"]
        base = d["boxes"]["baseline_source"]
        if len(other) != len(base):
            raise ValueError("Inconsistent candidate sets")
        ranks = []
        used = set()
        for r, b in zip(cases(d), base):
            def distance(c):
                return sum((b[k]+b[k+2]-c[k]-c[k+2])**2 for k in (0, 1))
            j = min(range(len(other)), key=lambda j: distance(other[j]))
            if j in used:
                raise ValueError("Ambiguous estimator correspondence")
            used.add(j)
            gap = max(abs(x-y) for x,y in zip(r["model"], dimensions(other[j])))
            ranks.append((gap, discrepancy(r) > TOLERANCE))
        results.append(dict(building=bid, **{str(f): at_budget(ranks, f) for f in (0.1, 0.25, 0.5)}))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    print(json.dumps(audit(parser.parse_args().directory), indent=2))
