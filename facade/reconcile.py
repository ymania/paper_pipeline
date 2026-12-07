"""Compare one SAM frame against an existing local, single-texture IFC mesh."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

import numpy as np


def assign(matrix, threshold):
    from scipy.optimize import linear_sum_assignment

    if not 0 < threshold <= 1:
        raise ValueError("Invalid matching threshold")
    valid = matrix >= threshold
    # First maximise number of valid matches, then their total overlap.
    rows, cols = linear_sum_assignment(
        -valid.astype(float) * (1 + min(matrix.shape) + matrix)
    )
    return {int(r): int(c) for r, c in zip(rows, cols) if valid[r, c]}


def reconcile(
    source, texture, masks_path, out, threshold, reference=None, links=None, hide=()
):
    from PIL import Image, ImageDraw, ImageFont
    import ifcopenshell as ifc
    import ifcopenshell.api as api
    from ifcopenshell.util.placement import get_local_placement
    from ifcopenshell.util.element import get_psets

    f = ifc.open(str(source))
    textures = f.by_type("IfcImageTexture")
    if len(textures) != 1 or textures[0].URLReference != texture.name:
        raise ValueError("Expected one matching local texture")
    im = Image.open(texture).convert("RGB")
    with np.load(masks_path, allow_pickle=False) as data:
        masks = data["masks"].astype(bool)
        boxes = data["boxes"]
        if (
            str(data["image_sha256"])
            != hashlib.sha256(texture.read_bytes()).hexdigest()
        ):
            raise ValueError("Masks belong to another image")
    k, h, w = masks.shape
    if k == 0 or boxes.shape != (k, 4) or not np.isclose(im.width / im.height, w / h):
        raise ValueError("Invalid masks or aspect ratio")
    mapped = {m.MappedTo.id(): m for m in f.by_type("IfcIndexedTriangleTextureMap")}
    mesh = []
    context = []
    windows = []
    rows = []
    mask_areas = np.count_nonzero(masks, axis=(1, 2))
    for obj in f.by_type("IfcElement"):
        (rep,) = obj.Representation.Representations
        (item,) = rep.Items
        tex = mapped[item.id()]
        if item.PnIndex or tuple(tex.Maps) != (textures[0],):
            raise ValueError("Unsupported tessellation mapping")
        points = np.asarray(item.Coordinates.CoordList)
        pose = get_local_placement(obj.ObjectPlacement)
        xyz = (points @ pose[:3, :3].T + pose[:3, 3])[np.asarray(item.CoordIndex) - 1]
        uv = np.array(tex.TexCoords.TexCoordsList)
        uv[:, 1] = 1 - uv[:, 1]
        tri = uv[np.asarray(tex.TexCoordIndex) - 1]
        target = context if obj.Name in hide else mesh
        target.append(np.concatenate([xyz, tri], axis=2).reshape(-1, 5))
        if not obj.is_a("IfcWindow"):
            continue
        raster = Image.new("1", (w, h))
        draw = ImageDraw.Draw(raster)
        for polygon in tri * [w, h]:
            draw.polygon([tuple(v) for v in polygon], fill=1)
        bounds = raster.getbbox()
        if bounds is None:
            rows.append([0.0] * k)
        else:
            x0, y0, x1, y1 = bounds
            existing = np.asarray(raster.crop(bounds), dtype=bool)
            intersect = np.count_nonzero(masks[:, y0:y1, x0:x1] & existing, axis=(1, 2))
            union = mask_areas + np.count_nonzero(existing) - intersect
            rows.append((intersect / np.maximum(union, 1)).tolist())
        windows.append(obj)
    if not windows:
        raise ValueError("Expected existing IFC windows")
    matrix = np.array(rows)
    matches = assign(matrix, threshold)
    out.mkdir(parents=True, exist_ok=False)
    digest = hashlib.sha256(texture.read_bytes()).hexdigest()
    report = dict(
        texture_sha256=digest,
        model_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        mask_sha256=hashlib.sha256(masks_path.read_bytes()).hexdigest(),
        threshold=threshold,
        windows=[],
        iou=rows,
        unassigned_prompts=[i + 1 for i in range(k) if i not in matches.values()],
    )
    refs = {}
    if bool(links) != bool(reference):
        raise ValueError("Provide both --reference and --links")
    if reference:
        other = Image.open(reference).convert("RGB")
        refs = json.loads(links.read_text(encoding="utf-8-sig"))
        for key, b in refs.items():
            if (
                int(key) not in report["unassigned_prompts"]
                or len(b) != 4
                or not 0 <= b[0] < b[2] <= 1
                or not 0 <= b[1] < b[3] <= 1
            ):
                raise ValueError("Invalid reference link")
        report["manual_links"] = refs
        report["reference_sha256"] = hashlib.sha256(reference.read_bytes()).hexdigest()
    for i, win in enumerate(windows):
        entry = {
            "Status": "Review",
            "Evidence": "SingleFrame",
            "TextureSHA256": digest,
            "Prompt": matches[i] + 1 if i in matches else 0,
            "MatchedIoU": float(matrix[i, matches[i]]) if i in matches else 0.0,
        }
        ps = api.run("pset.add_pset", f, product=win, name="ImageReview")
        api.run("pset.edit_pset", f, pset=ps, properties=entry.copy())
        report["windows"].append(dict(id=win.GlobalId, name=win.Name, **entry))
    (out / "review.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    textures[0].URLReference = "texture.jpg"
    (out / "texture.jpg").write_bytes(texture.read_bytes())
    f.write(str(out / "review.ifc"))
    check = ifc.open(str(out / "review.ifc"))
    for win in windows:
        assert (
            get_psets(check.by_guid(win.GlobalId))["ImageReview"]["Status"] == "Review"
        )
    verts = np.concatenate(mesh + context)
    xyz = verts[:, :3]
    xyz -= (xyz.max(0) + xyz.min(0)) / 2
    xyz /= np.abs(xyz).max()
    rgb = np.asarray(im.resize((w, h)))
    overlay = rgb.copy()
    for i, mask in enumerate(masks):
        color = [0, 245, 191] if i in matches.values() else [255, 126, 30]
        overlay[mask] = 0.4 * rgb[mask] + 0.6 * np.array(color)
    picture = Image.fromarray(overlay)
    ink = ImageDraw.Draw(picture)
    for idx in report["unassigned_prompts"]:
        left, top, right, bottom = boxes[idx - 1]
        size = max(10, round(0.42 * min(right - left, bottom - top)))
        ink.text(
            ((left + right) / 2, (top + bottom) / 2),
            str(idx),
            anchor="mm",
            font=ImageFont.load_default(size=size),
            fill="white",
            stroke_width=2,
            stroke_fill="#703315",
        )
    picture.save(out / "review.png", compress_level=1)

    def encode(pic):
        buf = io.BytesIO()
        pic.save(buf, "JPEG", quality=92)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

    def crop(pic, box):
        x1, y1, x2, y2 = np.asarray(box) * np.array(pic.size * 2)
        width = max(x2 - x1, y2 - y1) * 2.6
        x, y = (x2 + x1) / 2, (y2 + y1) / 2
        region = pic.crop((x - width / 2, y - width / 3, x + width / 2, y + width / 3))
        return encode(region)

    cases = []
    for idx in report["unassigned_prompts"]:
        box = boxes[idx - 1] / np.array([w, h, w, h])
        cases.append(
            dict(
                id=idx,
                crop=crop(im, box),
                box=box.tolist(),
                ref=crop(other, refs[str(idx)]) if str(idx) in refs else None,
            )
        )
    payload = dict(
        focus=sum(len(m) for m in mesh),
        cases=cases,
        matched=len(matches),
        total=len(windows),
        evidence={
            key: val
            for key, val in report.items()
            if key.endswith("_sha256") or key in ("threshold", "manual_links")
        },
        vertices=base64.b64encode(verts.astype("<f4").tobytes()).decode(),
        images=[encode(im), encode(picture)],
    )
    html = Path(__file__).with_name("viewer.html").read_text(encoding="utf8")
    (out / "viewer.html").write_text(
        html.replace("/*PAYLOAD*/null", json.dumps(payload)), encoding="utf8"
    )
    print(len(matches), "matched of", k, "prompts and", len(windows), "IFC windows")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "texture", "masks_path", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("--threshold", type=float, default=0.5)
    p.add_argument("--reference", type=Path)
    p.add_argument("--links", type=Path)
    p.add_argument(
        "--hide",
        nargs="+",
        default=[],
        help="Initially hide named elements in the viewer only",
    )
    reconcile(**vars(p.parse_args()))
