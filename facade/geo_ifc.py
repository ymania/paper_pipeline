"""Materialise a local metric facade from planar opening estimates. Depths illustrative."""

import argparse
import json
from pathlib import Path
import numpy as np
import ifcopenshell
import ifcopenshell.api as api
import ifcopenshell.geom as geom
from ifcopenshell.util.shape import get_volume


def export(result, path, unit):
    if not np.isfinite(unit) or unit <= 0:
        raise ValueError("Supply the positive source-unit to metre conversion")
    m = ifcopenshell.file(schema="IFC4")

    def call(operation, **kw):
        return api.run(operation, m, **kw)

    def obj(kind, name):
        return call("root.create_entity", ifc_class="Ifc" + kind, name=name)

    project = obj("Project", "Gold Coast / calibrated facade")
    call("unit.assign_unit", units=[call("unit.add_si_unit", unit_type="LENGTHUNIT")])
    ctx = call("context.add_context", context_type="Model")
    body = call(
        "context.add_context",
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=ctx,
    )
    parent = project
    for k in ("Site", "Building", "BuildingStorey"):
        child = obj(k, k)
        call("aggregate.assign_object", relating_object=parent, products=[child])
        call("geometry.edit_object_placement", product=child)
        parent = child

    def solid(kind, name, x, y, z, w, d, h):
        el = obj(kind, name)
        if kind != "OpeningElement":
            call("spatial.assign_container", products=[el], relating_structure=parent)
        rep = call(
            "geometry.add_wall_representation",
            context=body,
            length=float(w),
            thickness=float(d),
            height=float(h),
        )
        call("geometry.assign_representation", product=el, representation=rep)
        mat = np.eye(4)
        mat[:3, 3] = [x, y, z]
        call("geometry.edit_object_placement", product=el, matrix=mat)
        return el

    width, height = np.array(result["extent"]) * unit
    wall = solid("Wall", "Wall 23 / local frame", 0, 0, 0, width, 0.22, height)
    pset = call("pset.add_pset", product=wall, name="Reconstruction")
    call(
        "pset.edit_pset",
        pset=pset,
        properties={
            "WallThicknessAssumed": True,
            "CoordinateFrame": "Local facade",
            "InputOrigin": json.dumps(result["origin"]),
            "InputAxes": json.dumps(result["axes"]),
            "MetresPerInputUnit": unit,
        },
    )
    area = width * height
    for row in result["rows"]:
        x, z, r, t = np.array(row["repeat"]) * unit
        w, h = r - x, t - z
        op = solid("OpeningElement", row["id"] + " opening", x, -0.01, z, w, 0.24, h)
        call("feature.add_feature", feature=op, element=wall)
        win = solid("Window", row["id"], x, 0.08, z, w, 0.025, h)
        win.OverallWidth = float(w)
        win.OverallHeight = float(h)
        call("feature.add_filling", opening=op, element=win)
        ps = call("pset.add_pset", product=win, name="Reconstruction")
        call(
            "pset.edit_pset",
            pset=ps,
            properties={
                "EvaluationSplit": row["split"],
                "Source": "Gold Coast weakly labelled cloud",
                "Geometry": "Estimated rectangular opening",
                "DepthAssumed": True,
            },
        )
        area -= w * h
    m.write(str(path))
    check = ifcopenshell.open(str(path))
    shape = geom.create_shape(geom.settings(), check.by_type("IfcWall")[0])
    if abs(get_volume(shape.geometry) - area * 0.22) > 1e-5 or len(
        check.by_type("IfcRelFillsElement")
    ) != len(result["rows"]):
        raise ValueError("Exported IFC volume or filling count differs")
    print("Verified cut wall volume", get_volume(shape.geometry), "m3")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--metres-per-unit", type=float, required=True)
    a = p.parse_args()
    export(json.loads(a.experiment.read_text()), a.out, a.metres_per_unit)
