"""Rectangle fitting on a vertical facade from a labelled LAS/LAZ and a wall carrier."""

from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
import laspy
import numpy as np


def frame(carrier):
    root = ET.parse(carrier)
    points = np.fromstring(
        root.find(".//{*}exterior/{*}LinearRing/{*}posList").text, sep=" "
    ).reshape(-1, 3)
    if points.shape != (5, 3) or not np.allclose(points[0], points[-1], rtol=0):
        raise ValueError(
            "Supply one rectangular carrier, ordered bottom-left, bottom-right, top-right, top-left"
        )
    origin = points[0]
    axes = points[[1, 3]] - origin
    extent = np.linalg.norm(axes, axis=1)
    if np.min(extent) <= 0:
        raise ValueError("Empty carrier")
    axes = axes / extent[:, None]
    if abs(axes[0] @ axes[1]) > 1e-5 or not np.allclose(
        points[2] - origin,
        (points[1] - origin) + (points[3] - origin),
        atol=0.001,
        rtol=0,
    ):
        raise ValueError("Carrier is not rectangular")
    return origin, axes, extent


def read_geometry(path):
    fields = (
        laspy.DecompressionSelection.base().decompress_z().decompress_classification()
    )
    return laspy.read(path, decompression_selection=fields)


def samples(las, plane, pixel, depth, fast=False):
    origin, axes, extent = plane
    if pixel <= 0 or depth <= 0 or not np.isfinite([pixel, depth]).all():
        raise ValueError("Invalid sampling parameters")
    size = np.ceil(extent / pixel).astype(int)
    if np.prod(size) > 8_000_000:
        raise ValueError("Raster exceeds 8 million cells")
    basis = np.vstack([axes, np.cross(*axes)])
    if fast and np.all(np.count_nonzero(basis, axis=1) == 1):
        coords = (las.X, las.Y, las.Z)

        def project(axis):
            j = np.argmax(abs(axis))
            values = np.ascontiguousarray(coords[j]).astype(np.float64)
            values *= las.header.scales[j]
            values += las.header.offsets[j]
            values -= origin[j]
            if axis[j] < 0:
                values *= -1
            return values

        u, v, n = map(project, basis)
    else:
        rel = np.column_stack(
            [np.asarray(v) - o for v, o in zip((las.x, las.y, las.z), origin)]
        )
        u, v, n = (rel @ basis.T).T
    keep = (
        (np.abs(n) <= depth) & (u >= 0) & (v >= 0) & (u <= extent[0]) & (v <= extent[1])
    )
    flat = np.minimum((v[keep] / pixel).astype(int), size[1] - 1) * size[
        0
    ] + np.minimum((u[keep] / pixel).astype(int), size[0] - 1)
    return flat, np.asarray(las.classification)[keep], tuple(size[::-1])


def window_pixels(flat, labels, shape, fast=True):
    n = int(np.prod(shape))
    # Reproduce plurality among *all* classes, including ties won by lower class.
    if fast:
        win = np.bincount(flat[labels == 3], minlength=n)
        candidate = win > 0
        for label in np.flatnonzero(np.bincount(labels)):
            if label != 3:
                other = np.bincount(flat[labels == label], minlength=n)
                candidate &= (win > other) if label < 3 else (win >= other)
    else:
        cats = np.unique(labels)
        if not len(cats):
            return np.zeros(shape, np.uint8)
        index = np.vectorize(dict(zip(cats, range(len(cats)))).get)(labels)
        counts = np.zeros((n, len(cats)), dtype=np.uint32)
        np.add.at(counts, (flat, index), 1)
        candidate = (cats[counts.argmax(1)] == 3) & (counts.max(1) > 0)
    return candidate.reshape(shape).astype(np.uint8)


def fit(mask, pixel, robust=True):
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    boxes = []
    for contour in contours:
        if not 100 <= cv2.contourArea(contour) <= 10000:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        b = [x, y, x + w, y + h]
        if robust:
            # Median left/right intercept across occupied scan lines and vice versa.
            patch = mask[y : y + h, x : x + w].astype(bool)
            component = np.zeros_like(patch, np.uint8)
            cv2.drawContours(
                component, [contour - np.array([[[x, y]]], np.int32)], -1, 1, -1
            )
            patch &= component.astype(bool)
            rows = patch[patch.any(1)]
            cols = patch.T[patch.any(0)]
            b = [
                x + np.median(rows.argmax(1)),
                y + np.median(cols.argmax(1)),
                x + w - np.median(rows[:, ::-1].argmax(1)),
                y + h - np.median(cols[:, ::-1].argmax(1)),
            ]
        if b[2] > b[0] and b[3] > b[1]:
            boxes.append(b)
    return (
        np.array(sorted(boxes, key=lambda b: (b[1], b[0])), float).reshape(-1, 4)
        * pixel
    )


def predict(las, plane, pixel, depth, method):
    flat, labels, shape = samples(las, plane, pixel, depth, fast=method != "legacy")
    mask = window_pixels(flat, labels, shape, fast=method != "legacy")
    return fit(mask, pixel, robust=method == "robust")


def calibrate(proposals, targets):
    if len(proposals) < 3 or proposals.shape != targets.shape:
        raise ValueError("Need at least three paired calibration windows")
    return np.median(targets - proposals, axis=0)


def corrected(boxes, offset, extent):
    result = boxes + offset
    result = np.clip(result, 0, np.tile(extent, 2))
    if np.any(result[:, 2:] <= result[:, :2]):
        raise ValueError("Correction collapsed an opening")
    return result


def bay_templates(targets, pixel):
    """Admit a column only if three calibration windows agree within one raster cell."""
    groups = []
    for b in sorted(targets, key=lambda r: r[0] + r[2]):
        for group in groups:
            if np.max(np.abs(b[[0, 2]] - group[0][[0, 2]])) <= pixel:
                group.append(b)
                break
        else:
            groups.append([b])
    return [
        np.median(np.asarray(g)[:, [0, 2]], axis=0).tolist()
        for g in groups
        if len(g) >= 3
    ]


def repeat_edges(boxes, templates, pixel):
    result = boxes.copy()
    for b in result:
        candidates = [
            np.array(t)
            for t in templates
            if np.max(np.abs(b[[0, 2]] - t)) <= max(2 * pixel, 0.12 * (t[1] - t[0]))
        ]
        if len(candidates) == 1:
            b[[0, 2]] = candidates[0]
    return result


def save_obj(path, boxes, extent):
    """Local facade coordinates. Triangulate wall with real openings, add glazing separately."""
    levels = np.unique(np.r_[0, extent[1], boxes[:, 1], boxes[:, 3]])
    lines = [
        "# local coordinates in input units; glass offset for display only",
        "o Wall",
    ]
    start = 1
    for z0, z1 in zip(levels[:-1], levels[1:]):
        holes = boxes[(boxes[:, 1] < z1) & (boxes[:, 3] > z0)]
        left = 0.0
        for x0, x1 in sorted(holes[:, [0, 2]].tolist()) + [[extent[0], extent[0]]]:
            if x0 > left:
                lines.extend(
                    f"v {x:.8f} 0 {z:.8f}"
                    for x, z in [(left, z0), (x0, z0), (x0, z1), (left, z1)]
                )
                lines.append("f " + " ".join(map(str, range(start, start + 4))))
                start += 4
            left = max(left, x1)

    for idx, (l, b, r, t) in enumerate(boxes, 1):
        lines.append(f"o Window_{idx:03d}")
        lines.extend(
            f"v {x:.8f} 0.01 {z:.8f}" for x, z in [(l, b), (r, b), (r, t), (l, t)]
        )
        lines.append("f " + " ".join(map(str, range(start, start + 4))))
        start += 4
    Path(path).write_text("\n".join(lines) + "\n", encoding="ascii")


def make_project(las, carrier, out, pixel=0.25, depth=2.5, offset=None):
    import json, hashlib
    from .workbench import build

    plane = frame(carrier)
    pred = predict(read_geometry(las), plane, pixel, depth, "robust")
    params = json.loads(offset.read_text()) if offset else {"offset": [0] * 4}
    if (
        offset
        and params.get("carrier_sha256")
        != hashlib.sha256(carrier.read_bytes()).hexdigest()
    ):
        raise ValueError("Calibration belongs to a different carrier")
    if offset and params.get("pixel") != pixel:
        raise ValueError("Calibration grid differs")
    pred = repeat_edges(
        corrected(pred, params["offset"], plane[2]), params.get("templates", []), pixel
    )
    out.mkdir(parents=True, exist_ok=False)
    save_obj(out / "facade.obj", pred, plane[2])
    model = dict(
        schema=1,
        mode="inference",
        name=las.stem,
        origin=plane[0].tolist(),
        axes=plane[1].tolist(),
        extent=plane[2].tolist(),
        rows=[
            dict(id=f"W{i + 1:02d}", split="new", repeat=b.tolist())
            for i, b in enumerate(pred)
        ],
    )
    (out / "model.json").write_text(json.dumps(model), encoding="utf8")
    build(out / "model.json", out / "workbench.html")
    return len(pred)


def main():
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    for a in ("las", "carrier", "out"):
        p.add_argument(a, type=Path)
    p.add_argument("--pixel", type=float, default=0.25)
    p.add_argument("--depth", type=float, default=2.5)
    p.add_argument("--offset", type=Path, help="Previously fitted calibration JSON")
    a = p.parse_args()
    print(make_project(**vars(a)), "openings")


if __name__ == "__main__":
    main()
