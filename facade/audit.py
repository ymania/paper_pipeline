"""Control both the observed evidence and the number of released bays."""

import argparse
import json
from pathlib import Path
import numpy as np
from .benchmark import scene, calibrate
from .decision import LOSS, PRIOR, survey


def fixed_release(posterior, truth, count):
    risks = posterior @ LOSS[:4].T
    ids = risks.min(1).argsort(kind="stable")[:count]
    action = risks[ids].argmin(1)
    return [LOSS[action, truth[ids]].sum(), (action != truth[ids]).sum()]


def compare(seed, scenes, budget):
    if scenes < 2 or seed < 0:
        raise ValueError("Need two or more scenes and a nonnegative seed")
    b = calibrate(seed + scenes)
    T = (1 - b) * np.eye(4) + b * (1 - np.eye(4)) / 3
    rows = []
    counts = [6, 12, 18, 24]
    for s in range(seed, seed + scenes):
        channel, cost, obs, truth = scene(s, True)
        naive = survey(channel, cost, obs.__getitem__, budget, "entropy", s)
        p = np.asarray(naive["posterior"])
        # Recover the likelihood up to a per-cell constant, then marginalise z.
        corrected = ((p / PRIOR) @ T) * PRIOR
        corrected /= corrected.sum(1, keepdims=True)
        rows.append(
            [[fixed_release(q, truth, k) for q in (p, corrected)] for k in counts]
        )
    rows = np.array(rows)
    diff = rows[:, :, 1, 0] - rows[:, :, 0, 0]
    ids = np.random.default_rng(10).integers(scenes, size=(2000, scenes))
    ci = np.quantile(diff[ids].mean(1), [0.025, 0.975], axis=0).T
    return dict(
        seed=seed,
        scenes=scenes,
        budget=budget,
        bias=b,
        counts=counts,
        axes=["count", "naive/corrected", "release_loss/errors"],
        means=rows.mean(0).tolist(),
        paired_loss_ci=ci.tolist(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, default=10000)
    parser.add_argument("--scenes", type=int, default=500)
    parser.add_argument("--budget", type=float, default=10)
    a = parser.parse_args()
    with a.out.open("x") as file:
        json.dump(compare(a.seed, a.scenes, a.budget), file, indent=2)
