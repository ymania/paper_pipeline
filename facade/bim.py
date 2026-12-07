"""IFC4 demonstrator for the synthetic geometry only."""

import numpy as np


def export(result, path):
    import ifcopenshell as ifc
    import ifcopenshell.api as api
    import ifcopenshell.geom as geom
    from ifcopenshell.util.shape import get_volume

    f = ifc.file(schema="IFC4")

    def call(key, **kwargs):
        return api.run(key, f, **kwargs)

    def entity(kind, name):
        return call("root.create_entity", ifc_class="Ifc" + kind, name=name)

    parent = entity("Project", "Synthetic facade - dimensions illustrative")
    call(
        "unit.assign_unit",
        units=[
            call("unit.add_si_unit", unit_type=t + "UNIT")
            for t in ("LENGTH", "AREA", "VOLUME")
        ],
    )
    context = call("context.add_context", context_type="Model")
    body = call(
        "context.add_context",
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=context,
    )
    for kind in ("Site", "Building", "BuildingStorey"):
        child = entity(kind, kind)
        call("aggregate.assign_object", products=[child], relating_object=parent)
        call("geometry.edit_object_placement", product=child)
        parent = child

    def box(kind, name, xyz, w, h, depth):
        obj = entity(kind, name)
        if kind != "OpeningElement":
            call("spatial.assign_container", products=[obj], relating_structure=parent)
        rep = call(
            "geometry.add_wall_representation",
            context=body,
            length=w,
            height=h,
            thickness=depth,
        )
        call("geometry.assign_representation", product=obj, representation=rep)
        mat = np.eye(4)
        mat[:3, 3] = xyz
        call("geometry.edit_object_placement", product=obj, matrix=mat)
        return obj

    layouts = [[], [(1.4, 1.2)], [(0.8, 2.4)], [(0.5, 1.2), (2.3, 1.2)], []]
    volume = 0
    windows = 0
    for i, a in enumerate(result["action"]):
        x, z = i % 6 * 4, i // 6 * 3
        status = "Review" if a == 4 else "Provisional"
        panel = box(
            "BuildingElementProxy" if a == 4 else "Wall",
            f"{status} bay {i}",
            (x, 0, z),
            4,
            3,
            0.3,
        )
        views = [str(t["view"]) for t in result["trace"] if t["reading"][i] >= 0]
        props = {
            "Status": status,
            "Bay": i,
            "Views": ",".join(views) or "none",
            "Source": "Synthetic",
            "ExpectedLoss": float(np.dot(result["loss"][a], result["posterior"][i])),
        }

        def annotate(obj):
            ps = call("pset.add_pset", product=obj, name="SurveyEvidence")
            call("pset.edit_pset", pset=ps, properties=props.copy())

        annotate(panel)
        if a != 4:
            volume += 3.6
        for j, (offset, width) in enumerate(layouts[a]):
            opening = box(
                "OpeningElement",
                f"O{i}.{j}",
                (x + offset, -0.1, z + 0.9),
                width,
                1.5,
                0.5,
            )
            call("feature.add_feature", feature=opening, element=panel)
            win = box(
                "Window", f"W{i}.{j}", (x + offset, 0.14, z + 0.9), width, 1.5, 0.04
            )
            win.OverallWidth, win.OverallHeight = width, 1.5
            call("feature.add_filling", opening=opening, element=win)
            annotate(win)
            windows += 1
            volume -= width * 1.5 * 0.3
    f.write(str(path))
    check = ifc.open(str(path))
    actual = 0
    for wall in check.by_type("IfcWall"):
        shape = geom.create_shape(geom.settings(), wall)
        actual += get_volume(shape.geometry)
    if (
        abs(actual - volume) > 1e-5
        or len(check.by_type("IfcRelFillsElement")) != windows
    ):
        raise RuntimeError("IFC round-trip failed")
