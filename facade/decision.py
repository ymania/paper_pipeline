"""Finite-state Bayes decisions. No scene labels or unselected readings here."""

import numpy as np

# Columns are true states: empty, narrow, wide, pair. Last action defers.
LOSS = np.array(
    [[0, 6, 6, 12], [4, 0, 2, 8], [4, 2, 0, 8], [8, 6, 6, 0], [1, 1, 1, 1]], dtype=float
)
PRIOR = np.array([0.22, 0.28, 0.32, 0.18])
METHODS = ("random", "coverage", "repeat", "entropy", "risk", "stop", "terminal")


def entropy(p):
    return -(p * np.log(np.maximum(p, 1e-300))).sum(axis=-1)


def decide(p, loss=LOSS):
    costs = p @ loss.T
    return costs.argmin(-1), costs.min(-1)


def gains(p, channel, loss=LOSS):
    """channel[v,cell,reading,state]. Integrate over every possible reading.
    Bayes risk is homogeneous in unnormalised mass, avoiding division by zero.
    """
    joint = channel * p[None, :, None, :]
    after = decide(joint, loss)[1].sum(-1)
    risk = np.maximum(0, decide(p, loss)[1] - after)
    info = entropy(joint.sum(-1)) - (entropy(channel.swapaxes(-1, -2)) * p).sum(-1)
    return risk.sum(-1), info.sum(-1)


def survey(
    channel, cost, observe, budget, method, seed=0, price=0.25, loss=LOSS, bias=0.0
):
    """observe(v) reveals one integer vector; -1 means outside planned footprint.
    A uniform channel represents a missing observation. Costs are positive units.
    """
    channel = np.asarray(channel, float)
    cost = np.asarray(cost, float)
    loss = np.asarray(loss, float)
    if (
        channel.ndim != 4
        or channel.shape[-2:] != (4, 4)
        or min(channel.shape) < 1
        or (channel < 0).any()
        or not np.allclose(channel.sum(-2), 1)
        or cost.shape != (len(channel),)
        or not np.isfinite(cost).all()
        or (cost <= 0).any()
        or method not in METHODS
        or not np.isfinite([budget, price]).all()
        or min(budget, price) < 0
        or not 0 <= bias <= 1
        or loss.shape != (5, 4)
        or not np.isfinite(loss).all()
        or (loss < 0).any()
        or decide(PRIOR, loss)[0] != 4
    ):
        raise ValueError("Invalid survey design or prior permits unsupported release")
    footprint = np.any(channel != 0.25, axis=(-2, -1))
    n = channel.shape[1]
    # T[z,h] = P(shared appearance z | physical state h).
    T = (1 - bias) * np.eye(4) + bias * (1 - np.eye(4)) / 3
    joint = T * PRIOR
    appearance = joint.sum(1)
    reverse = joint / appearance[:, None]
    effective = loss @ reverse.T
    p = np.tile(appearance, (n, 1))
    seen = np.zeros(n, int)
    unused = np.ones(len(cost), bool)
    rng = np.random.default_rng(seed)
    spent = 0.0
    trace = []
    reason = "budget_or_pool"
    while True:
        ids = np.flatnonzero(unused & (cost <= budget - spent))
        if not ids.size:
            break
        risk, info = gains(p, channel[ids], effective)
        terminal = method == "terminal" and budget - spent <= cost[ids].max()
        score = {
            "random": rng.random(len(ids)) * cost[ids],
            "coverage": footprint[ids] @ (seen == 0).astype(float),
            "repeat": footprint[ids] @ (1.0 / (1 + seen)),
            "entropy": info,
            "risk": risk,
            "stop": risk,
            "terminal": risk if terminal else info,
        }[method] / cost[ids]
        best = np.flatnonzero(np.isclose(score, score.max(), atol=1e-12, rtol=0))
        j = int(rng.choice(best))
        v = int(ids[j])
        if (method == "stop" or terminal) and score[j] <= price:
            reason = "one_step_value"
            break
        y = np.asarray(observe(v))
        if (
            y.shape != (n,)
            or y.dtype.kind not in "iu"
            or (y < -1).any()
            or (y > 3).any()
            or not np.array_equal(y >= 0, footprint[v])
        ):
            raise ValueError("Reading does not match planned footprint")
        q = p * channel[v, np.arange(n), np.maximum(y, 0)]
        if (q.sum(-1) == 0).any():
            raise ValueError("Impossible observation under the supplied channel")
        p = q / q.sum(-1, keepdims=True)
        seen += y >= 0
        unused[v] = False
        spent += float(cost[v])
        trace.append(
            dict(
                view=v,
                spent=spent,
                predicted_gain=float(risk[j]),
                reading=y.tolist(),
                action=decide(p, effective)[0].tolist(),
            )
        )
    p = p @ reverse
    action, expected = decide(p, loss)
    return dict(
        action=action.tolist(),
        posterior=p.tolist(),
        trace=trace,
        expected=float(expected.sum()),
        spent=spent,
        reason=reason,
        loss=loss.tolist(),
        price=price,
        bias=bias,
        method=method,
    )
