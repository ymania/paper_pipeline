"""Frozen, zero-target-window-label transfer on the Gold Coast test buildings."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import shapely
from lxml import etree
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from .geometry import calibrate, corrected, fit, read_geometry, window_pixels
from .geo_eval import references
from .refinement import fuse

PIXEL = 0.25
DEPTH = 2.5


def surfaces(gml):
    """Wall exteriors only. Skip opening-only WallSurface records."""
    for i, (_, wall) in enumerate(
        etree.iterparse(str(gml), events=("end",), tag="{*}WallSurface")
    ):
        for j, ring in enumerate(
            wall.findall(
                "{*}lod3MultiSurface/{*}MultiSurface/{*}surfaceMember/{*}Polygon/{*}exterior/{*}LinearRing/{*}posList"
            )
        ):
            vertices = np.fromstring(ring.text, sep=" ").reshape(-1, 3)
            if len(vertices) < 4:
                continue
            center = vertices[:-1].mean(0)
            _, _, vh = np.linalg.svd(vertices[:-1] - center, full_matrices=False)
            if abs(vh[-1, 2]) > 0.10:
                continue
            u = np.cross([0.0, 0.0, 1.0], vh[-1])
            u /= np.linalg.norm(u)
            if u[np.argmax(abs(u))] < 0:
                u = -u
            axes = np.array([u, [0, 0, 1.0]])
            uv = (vertices - center) @ axes.T
            low = uv.min(0)
            size = np.ptp(uv, axis=0)
            poly = Polygon(uv - low).buffer(0)
            if min(size) <= 0 or poly.area == 0:
                continue
            yield (i, j), (center + low @ axes, axes, size), poly
        wall.clear()


def select_surface(xyz, gml):
    best = None
    for key, plane, poly in surfaces(gml):
        origin, axes, extent = plane
        # World-axis bounding box excludes distant walls cheaply.
        corners = (
            origin + np.array([[0, 0], extent, [extent[0], 0], [0, extent[1]]]) @ axes
        )
        subset = np.flatnonzero(
            np.all(
                (xyz >= corners.min(0) - DEPTH) & (xyz <= corners.max(0) + DEPTH),
                axis=1,
            )
        )
        if best is not None and len(subset) <= best[0]:
            continue
        rel = xyz[subset] - origin
        ok = np.abs(rel @ np.cross(*axes)) <= DEPTH
        subset = subset[ok]
        uv = rel[ok] @ axes.T
        interior = (
            shapely.intersects_xy(poly, *uv.T)
            if hasattr(shapely, "intersects_xy")
            else shapely.contains_xy(poly, *uv.T)
        )
        n = int(interior.sum())
        if n and (best is None or n > best[0]):
            best = n, key, plane, poly, subset[interior], uv[interior]
    if best is None:
        raise ValueError("No observed wall exterior")
    return best


def score(boxes, truth, poly):
    pred = [box(*b).intersection(poly) for b in boxes]
    gt = [g.intersection(poly) for g in truth]
    p, t = unary_union(pred), unary_union(gt)
    denom = p.union(t).area
    matrix = np.zeros((len(pred), len(gt)))
    for i, shape in enumerate(pred):
        for j, g in enumerate(gt):
            if shape.intersects(g):
                matrix[i, j] = shape.intersection(g).area / max(
                    1e-12, shape.union(g).area
                )
    i, j = linear_sum_assignment(
        -(matrix >= 0.5).astype(float) * (min(matrix.shape) + 1 + matrix)
    )
    keep = matrix[i, j] >= 0.5
    pairs = list(zip(i[keep], j[keep]))
    n = len(pairs)
    return dict(
        iou=p.intersection(t).area / denom if denom else None,
        tp=n,
        fp=len(pred) - n,
        fn=len(gt) - n,
        precision=n / len(pred) if pred else None,
        recall=n / len(gt) if gt else None,
        edge_mae=float(np.mean([np.abs(boxes[i] - gt[j].bounds) for i, j in pairs]))
        if pairs
        else None,
    )


def evaluate(data, source, bid):
    gml = data / f"Building_{bid}.gml"
    cloudfile = data / f"bldg_{bid}_lazy_labeled_test.laz"
    las = read_geometry(cloudfile)
    xyz = np.column_stack((las.x, las.y, las.z))
    count, key, plane, poly, idx, uv = select_surface(xyz, gml)
    ext = plane[2]
    w, h = np.ceil(ext / PIXEL).astype(int)
    xy = np.clip((uv / PIXEL).astype(int), 0, [w - 1, h - 1])
    flat = xy[:, 1] * w + xy[:, 0]
    mask = window_pixels(flat, np.asarray(las.classification)[idx], (h, w))
    ref = [g for g in references(gml, plane) if poly.covers(g.centroid)]
    train = [r for r in source["rows"] if r["split"] == "cal"]
    metrics = {}
    coords = {}
    for name in ["baseline", "median"]:
        b = fit(mask, PIXEL, robust=name == "median")
        b = b[[poly.covers(box(*v).centroid) for v in b]] if len(b) else b
        bias = calibrate(
            np.array([r[name] for r in train]), np.array([r["ref"] for r in train])
        )
        for method, bs in [(name, b), (name + "_source", corrected(b, bias, ext))]:
            metrics[method] = score(bs, ref, poly)
            coords[method] = bs.tolist()
    fused = fuse(np.asarray(coords['baseline_source']), np.asarray(coords['median_source']))
    metrics['fusion_source'] = score(fused, ref, poly)
    coords['fusion_source'] = fused.tolist()
    return dict(
        building=bid,
        wall=list(key),
        wall_extent=ext.tolist(),
        points=count,
        grid_cell_support=min(1.0, len(np.unique(flat)) * PIXEL**2 / poly.area),
        reference_windows=len(ref),
        metrics=metrics,
        boxes=coords,
        reference=[list(g.bounds) for g in ref],
        outline=list(poly.convex_hull.exterior.coords),
        files={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [gml, cloudfile]
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--buildings", nargs="+", type=int, default=[0, 2, 3, 7])
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for bid in a.buildings:
        result = evaluate(a.data, json.loads(a.source.read_text()), bid)
        (a.out / f"building-{bid}.json").write_text(json.dumps(result, indent=2))
        print(
            bid,
            result["wall"],
            result["reference_windows"],
            result["metrics"],
            flush=True,
        )
