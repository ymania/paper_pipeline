"""Build a portable, offline facade review workbench from a completed experiment."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
from .novice import render


def build(experiment, out, campus=None, external=None):
    exp = json.loads(experiment.read_text(encoding="utf-8-sig"))
    if exp.get("schema") != 1 or not isinstance(exp["rows"], list):
        raise ValueError("Expected a geometry project")
    fresh = exp.get("mode") == "inference"
    exp["novice"] = render()
    if external and not fresh:
        exp["external"] = [
            json.loads((external / f"building-{i}.json").read_text(encoding="utf8"))
            for i in (0, 2, 3, 7)
        ]
    files = {
        ("model.json" if fresh else "experiment.json"): experiment,
        "facade.obj": experiment.with_name("facade.obj" if fresh else "robust.obj"),
    }
    if not fresh:
        from .geo_stress import stress

        exp["stress"] = stress(exp)
        controls = experiment.with_name("equal-controls.json")
        if controls.is_file():
            data = json.loads(controls.read_text(encoding="utf8"))
            exp["equal_controls"] = {k: v for k, v in data.items() if k != "splits"}
            files["equal-controls.json"] = controls
    if experiment.with_name("facade.ifc").is_file():
        files["facade.ifc"] = experiment.with_name("facade.ifc")
    if campus:
        files.update(
            {
                "campus.html": campus / "viewer.html",
                "review.ifc": campus / "review.ifc",
                "texture.jpg": campus / "texture.jpg",
            }
        )
    payload = dict(
        exp=exp,
        project=hashlib.sha256(experiment.read_bytes()).hexdigest(),
        files={
            key: base64.b64encode(path.read_bytes()).decode("ascii")
            for key, path in files.items()
        },
    )
    template = Path(__file__).with_name("workbench.html").read_text(encoding="utf8")
    out.write_text(
        template.replace(
            "/*DATA*/null",
            json.dumps(payload, ensure_ascii=True).replace("<", "\\u003c"),
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("experiment", "out"):
        p.add_argument(key, type=Path)
    p.add_argument("--campus", type=Path, help="Review directory from facade.reconcile")
    p.add_argument(
        "--external",
        type=Path,
        help="Directory with results for the four transfer buildings",
    )
    build(**vars(p.parse_args()))
