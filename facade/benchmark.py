"""Paired synthetic scenes. Truth is available only to generator and evaluator."""

import csv
import json
import numpy as np
from .decision import METHODS, PRIOR, survey


def scene(seed, shared=False):
    rng = np.random.default_rng(seed)
    truth = rng.choice(4, 24, p=PRIOR)
    x, y = np.tile(np.arange(6), 4), np.repeat(np.arange(4), 6)
    channels, costs = [], []
    for radius, quality, price in [(4, 0.68, 1), (2, 0.91, 2), (1, 0.97, 2)]:
        for u in (0, 2, 4, 5):
            for v in (0, 3):
                distance = np.maximum(abs(x - u), abs(y - v))
                prob = np.where(
                    distance <= radius, quality - 0.06 * distance / radius, 0.25
                )
                eye = np.eye(4)
                channels.append(
                    prob[:, None, None] * eye
                    + (1 - prob[:, None, None]) * (1 - eye) / 3
                )
                costs.append(price)
    channel = np.array(channels)
    wrong = rng.random(24) < 0.15
    latent = np.where(wrong & shared, (truth + rng.integers(1, 4, 24)) % 4, truth)
    probs = channel.transpose(0, 1, 3, 2)[:, np.arange(24), latent]
    readings = (rng.random((len(costs), 24, 1)) > probs.cumsum(-1)).sum(-1)
    readings[(channel == 0.25).all(axis=(-2, -1))] = -1
    return channel, costs, readings, truth


def evaluate(result, truth):
    a = np.array(result["action"])
    actual = np.array(result["loss"])[a, truth].sum()
    return dict(
        loss=float(actual),
        expected=result["expected"],
        total=float(actual + result["price"] * result["spent"]),
        spent=result["spent"],
        deferred=int(sum(a == 4)),
        wrong=int(sum((a != 4) & (a != truth))),
        false_empty=int(sum((a == 0) & (truth != 0))),
    )


def calibrate(start, size=40):
    # Independent labelled calibration scenes. One predetermined high-quality
    # observation per cell. E[agreement] = q - bias*(q-(1-q)/3).
    numerator = denominator = 0.0
    for s in range(start, start + size):
        channel, _, readings, truth = scene(s, True)
        cell = np.arange(len(truth))
        view = channel[:, :, 0, 0].argmax(0)
        q = channel[view, cell, 0, 0]
        numerator += (q - (readings[view, cell] == truth)).sum()
        denominator += (q - (1 - q) / 3).sum()
    return float(np.clip(numerator / denominator, 0, 1))


def benchmark(out, scenes, seed, budget, price):
    if scenes < 2 or seed < 0:
        raise ValueError("Require at least two scenes and nonnegative seed")
    rows = []
    estimate = calibrate(seed + scenes)
    summary = {"estimated_bias": estimate}
    for mode, shared, bias in [
        ("matched", False, 0),
        ("shared_error", True, 0),
        ("known_bias", True, 0.15),
        ("estimated", True, estimate),
    ]:
        by = {m: [] for m in METHODS}
        for s in range(seed, seed + scenes):
            channel, cost, readings, truth = scene(s, shared)
            for method in METHODS:
                result = survey(
                    channel,
                    cost,
                    readings.__getitem__,
                    budget,
                    method,
                    s,
                    price,
                    bias=bias,
                )
                metrics = evaluate(result, truth)
                by[method].append(metrics)
                rows.append(dict(mode=mode, seed=s, method=method, **metrics))
                if s == seed and method == "terminal":
                    (out / (mode + ".json")).write_text(json.dumps(result, indent=2))
        means = {
            m: {k: float(np.mean([r[k] for r in by[m]])) for k in metrics}
            for m in METHODS
        }
        # Paired scene bootstrap, not resampling individual cells or images.
        intervals = {}
        for method in ("risk", "stop", "terminal"):
            delta = np.array(
                [a["total"] - b["total"] for a, b in zip(by[method], by["entropy"])]
            )
            samples = np.random.default_rng(9).choice(delta, (2000, scenes)).mean(1)
            intervals[method] = [
                float(delta.mean()),
                *np.quantile(samples, [0.025, 0.975]).tolist(),
            ]
        summary[mode] = dict(means=means, total_minus_entropy_mean_ci95=intervals)
    with (out / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary.update(
        seed=seed, scenes=scenes, budget=budget, price=price, numpy=np.__version__
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
