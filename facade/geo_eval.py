"""Paired baseline, calibration, holdout and timing for a rectangular facade."""

import argparse
import hashlib
import json
import platform
from time import perf_counter
from pathlib import Path
from lxml import etree
import numpy as np
import laspy
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from .geometry import (
    frame,
    samples,
    fit,
    window_pixels,
    predict,
    corrected,
    calibrate,
    save_obj,
    read_geometry,
    bay_templates,
    repeat_edges,
)


def references(path, plane):
    origin, axes, extent = plane
    result = []
    for _, node in etree.iterparse(str(path), events=("end",), tag="{*}Window"):
        rings = []
        points = []
        for ring in node.findall(".//{*}Polygon/{*}exterior/{*}LinearRing/{*}posList"):
            xyz = np.fromstring(ring.text, sep=" ").reshape(-1, 3) - origin
            points.extend(xyz)
            uv = xyz @ axes.T
            geom = Polygon(uv).buffer(0)
            if geom.area > 0:
                rings.append(geom)
        if points and rings:
            pts = np.asarray(points)
            uv = pts @ axes.T
            if (
                np.all(np.abs(pts @ np.cross(*axes)) <= 2.5)
                and np.all(uv >= -2.5)
                and np.all(uv <= extent + 2.5)
            ):
                result.append(unary_union(rings))
        node.clear()
    return result


def pair(boxes, truth):
    shapes = [box(*b) for b in boxes]
    iou = np.array(
        [[p.intersection(t).area / p.union(t).area for t in truth] for p in shapes]
    )
    ix, jx = linear_sum_assignment(-((iou >= 0.5) * (1 + min(iou.shape) + iou)))
    if len(ix) != len(truth) or len(ix) != len(boxes) or np.min(iou[ix, jx]) < 0.5:
        raise ValueError(
            "Incomplete matching. Paired boundary analysis requires guaranteed correspondence."
        )
    return jx[np.argsort(ix)]


def audit(las_path, carrier, truth_path, original, out, repetitions=9):
    if repetitions < 3:
        raise ValueError("At least three paired runs")
    plane = frame(carrier)
    las = laspy.read(las_path)
    args = samples(las, plane, 0.25, 2.5)
    base = fit(window_pixels(*args, fast=False), 0.25, False)
    assert np.array_equal(window_pixels(*args, fast=False), window_pixels(*args))
    previous = references(original, plane)
    pidx = pair(base, previous)
    if not np.allclose(base, [previous[j].bounds for j in pidx], rtol=0, atol=1e-5):
        raise ValueError("Legacy reproduction differs from archived output")
    ref = references(truth_path, plane)
    robust = fit(window_pixels(*args), 0.25)
    j = pair(robust, ref)
    ib = pair(base, ref)
    base = base[np.argsort(ib)[j]]
    targets = np.array([ref[k].bounds for k in j])
    # Spatial split fixed at 40% of carrier height. Group using proposal coordinates.
    train = (robust[:, 1] + robust[:, 3]) * 0.5 < 0.4 * plane[2][1]
    models = {"baseline": base, "median": robust}
    for key, src in list(models.items()):
        offset = calibrate(src[train], targets[train])
        models[key + "_cal"] = corrected(src, offset, plane[2])
    off = calibrate(robust[train], targets[train])
    templates = bay_templates(targets[train], 0.25)
    models["repeat"] = repeat_edges(models["median_cal"], templates, 0.25)
    rows = []
    for i, k in enumerate(j):
        rows.append(
            dict(
                id=f"W{i + 1:02d}",
                split="cal" if train[i] else "test",
                ref=targets[i].tolist(),
                outline=list(ref[k].convex_hull.exterior.coords),
                **{m: b[i].tolist() for m, b in models.items()},
            )
        )
    metrics = {}
    for name, bs in models.items():
        ix = np.where(~train)[0]
        selected = [box(*bs[i]) for i in ix]
        gt = [ref[j[i]] for i in ix]
        pred, truth = unary_union(selected), unary_union(gt)
        metrics[name] = dict(
            edge_mae=float(np.abs(bs[ix] - targets[ix]).mean()),
            iou=pred.intersection(truth).area / pred.union(truth).area,
            area_mae=float(
                np.mean([abs(p.area - t.area) for p, t in zip(selected, gt)])
            ),
            instances=len(pair(bs[ix], gt)),
        )
    out.mkdir(parents=True, exist_ok=False)
    timer = {
        k: {m: [] for m in ("legacy", "robust")}
        for k in ("fit", "in_memory", "file_to_obj")
    }
    for run in range(repetitions + 1):
        for method in ("legacy", "robust") if run % 2 == 0 else ("robust", "legacy"):
            for scope in timer:
                t = perf_counter()
                if scope == "fit":
                    b = fit(
                        window_pixels(*args, fast=method != "legacy"),
                        0.25,
                        method != "legacy",
                    )
                else:
                    cloud = (
                        las
                        if scope == "in_memory"
                        else (
                            read_geometry(las_path)
                            if method == "robust"
                            else laspy.read(las_path)
                        )
                    )
                    b = predict(cloud, plane, 0.25, 2.5, method)
                if method == "robust":
                    b = repeat_edges(corrected(b, off, plane[2]), templates, 0.25)
                if scope == "file_to_obj":
                    save_obj(out / (method + ".obj"), b, plane[2])
                if run:
                    timer[scope][method].append(perf_counter() - t)
    result = dict(
        schema=1,
        extent=plane[2].tolist(),
        origin=plane[0].tolist(),
        axes=plane[1].tolist(),
        points=len(args[0]),
        cal=int(train.sum()),
        test=int((~train).sum()),
        offset=off.tolist(),
        templates=templates,
        metrics=metrics,
        seconds=timer,
        files={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [las_path, carrier, truth_path, original]
        },
        environment=dict(
            platform=platform.platform(), numpy=np.__version__, laspy=laspy.__version__
        ),
        rows=rows,
    )
    (out / "experiment.json").write_text(json.dumps(result, indent=2))
    (out / "calibration.json").write_text(
        json.dumps(
            dict(
                offset=off.tolist(),
                templates=templates,
                pixel=0.25,
                carrier_sha256=result["files"][carrier.name],
            )
        )
    )
    print(metrics)
    print(
        {
            k: {m: round(np.median(v), 4) for m, v in scopes.items()}
            for k, scopes in timer.items()
        }
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for a in ("las_path", "carrier", "truth_path", "original", "out"):
        p.add_argument(a, type=Path)
    p.add_argument("--repetitions", type=int, default=9)
    audit(**vars(p.parse_args()))
