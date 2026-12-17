"""Matched-trace, matched-coverage calibration controls on fresh scenes."""

import argparse
import json
from pathlib import Path
import numpy as np
from .audit import fixed_release
from .benchmark import calibrate, scene
from .decision import PRIOR, survey


def evidence(s):
    c, cost, obs, truth = scene(s, shared=True)
    result = survey(c, cost, obs.__getitem__, 10, "entropy", s)
    return np.asarray(result["posterior"]), truth


def normalise(x):
    return x / x.sum(axis=-1, keepdims=True)


def temperature(p, t):
    return normalise(p ** (1 / t))


def shrink(p, b):
    return (1 - b) * p + b * PRIOR


def controls(seed, scenes):
    if seed < 0 or scenes < 2:
        raise ValueError("Need a nonnegative seed and two or more scenes")
    start = seed + scenes
    train = [evidence(s) for s in range(start, start + 40)]
    p, y = map(np.concatenate, zip(*train))

    def fit(method, grid):
        return float(
            min(grid, key=lambda x: -np.log(method(p, x)[np.arange(len(y)), y]).mean())
        )

    t = fit(temperature, np.linspace(1, 10, 91))
    b = fit(shrink, np.linspace(0, 1, 101))
    bias = calibrate(start)
    T = (1 - bias) * np.eye(4) + bias * (1 - np.eye(4)) / 3
    names = ["independent", "temperature", "shrink", "latent"]
    counts = [6, 12, 18, 24]
    rows = []
    for s in range(seed, seed + scenes):
        p, y = evidence(s)
        models = [
            p,
            temperature(p, t),
            shrink(p, b),
            normalise(((p / PRIOR) @ T) * PRIOR),
        ]
        rows.append([[fixed_release(q, y, k) for q in models] for k in counts])
    rows = np.asarray(rows)
    ids = np.random.default_rng(11).integers(scenes, size=(2000, scenes))
    results = {}
    for i, k in enumerate(counts):
        losses = rows[:, i, :, 0]
        results[k] = {}
        for j, name in enumerate(names):
            delta = losses[:, -1] - losses[:, j]
            results[k][name] = dict(
                loss=float(losses[:, j].mean()),
                errors=float(rows[:, i, j, 1].mean()),
                latent_minus_method_ci95=np.quantile(
                    delta[ids].mean(1), [0.025, 0.975]
                ).tolist(),
            )
    return dict(
        seed=seed, scenes=scenes, temperature=t, shrink=b, bias=bias, results=results
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--seed", type=int, default=12000)
    p.add_argument("--scenes", type=int, default=500)
    a = p.parse_args()
    result = controls(a.seed, a.scenes)
    with a.out.open("x") as file:
        json.dump(result, file, indent=2)
