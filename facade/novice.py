import argparse
import json
import random
from pathlib import Path

MM_PER_UNIT = 304.8006096012192
TOLERANCE = 30


def dimensions(rect):
    return [round((rect[i + 2] - rect[i]) * MM_PER_UNIT) for i in (0, 1)]


def cases(data):
    refs = data["reference"]
    paired = set()
    rows = []
    for i, b in enumerate(data["boxes"]["baseline_source"]):
        j = min(range(len(refs)), key=lambda j: sum(
            (b[k] + b[k + 2] - refs[j][k] - refs[j][k + 2]) ** 2 for k in (0, 1)
        ))
        r = refs[j]
        overlap = max(0, min(r[2], b[2]) - max(r[0], b[0])) * max(
            0, min(r[3], b[3]) - max(r[1], b[1]))
        union = (r[2]-r[0])*(r[3]-r[1]) + (b[2]-b[0])*(b[3]-b[1]) - overlap
        if j in paired or overlap < union * 0.5:
            raise ValueError("Ambiguous rectangle pairing in study corpus")
        paired.add(j)
        rows.append(dict(id=f"B{data['building']}-W{i+1:03}", model=dimensions(b),
                         evidence=dimensions(r), building=data["building"]))
    if len(paired) != len(refs):
        raise ValueError("Incomplete reference pairing")
    return rows


def discrepancy(row):
    return max(abs(m - v) for m, v in zip(row["model"], row["evidence"]))


def generate(directory):
    rng = random.Random(20261207)
    tasks, stats = [], []
    for bid in (0, 2, 3, 7):
        rows = cases(json.loads((directory / f"building-{bid}.json").read_text()))
        stats.append(dict(building=bid, windows=len(rows), above_mm={
            str(t): sum(discrepancy(r) > t for r in rows) for t in (10, 30, 50)}))
        if not rows:
            continue
        rng.shuffle(rows)
        chosen = [next(r for r in rows if discrepancy(r) <= TOLERANCE),
                  next(r for r in rows if discrepancy(r) > TOLERANCE)]
        chosen.append(next(r for r in rows if r not in chosen))
        for index, row in enumerate(chosen):
            row = dict(row, evidence_id=row["id"])
            if index == 2:
                if bid == 7:
                    row["evidence_id"] = next(r["id"] for r in rows if r["id"] != row["id"])
                else:
                    row["evidence"] = [row["evidence"][0], None]
            tasks.append(row)
    return dict(version="gold-novice-1", tolerance=TOLERANCE,
                practice=tasks[:3], test=[tasks[i] for i in (7, 5, 3, 8, 4, 6)]), stats


def render(directory=None, arm="guided"):
    if arm not in ("guided", "card"):
        raise ValueError("Unknown study arm")
    if directory is None:
        bank = json.loads(Path(__file__).with_name("novice-bank.json").read_text())
    else:
        bank, _ = generate(directory)
    template = Path(__file__).with_name("novice.html").read_text(encoding="utf8")
    return template.replace('"__NOVICE_PAYLOAD__"', json.dumps(dict(**bank, arm=arm)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--arm", choices=("guided", "card"), default="guided")
    args = parser.parse_args()
    args.out.write_text(render(args.directory, args.arm), encoding="utf8")
    print(json.dumps(generate(args.directory)[1], indent=2))
