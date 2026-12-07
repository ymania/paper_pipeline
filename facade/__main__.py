import argparse
import json
from pathlib import Path
import numpy as np
from .decision import survey, METHODS
from .benchmark import benchmark


def main():
    p = argparse.ArgumentParser()
    commands = p.add_subparsers(dest="command", required=True)
    bench = commands.add_parser("benchmark")
    bench.add_argument("--scenes", type=int, default=500)
    bench.add_argument("--ifc", action="store_true")
    replay = commands.add_parser("replay")
    replay.add_argument("pool", type=Path)
    replay.add_argument("--method", choices=METHODS, default="terminal")
    replay.add_argument("--bias", type=float, default=0)
    for parser in (bench, replay):
        parser.add_argument("out", type=Path)
        parser.add_argument("--seed", type=int, default=5000)
        parser.add_argument("--budget", type=float, default=10)
        parser.add_argument("--price", type=float, default=0.25)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    if a.command == "benchmark":
        benchmark(a.out, a.scenes, a.seed, a.budget, a.price)
        if a.ifc:
            from .bim import export

            export(
                json.loads((a.out / "matched.json").read_text()),
                a.out / "synthetic.ifc",
            )
    else:
        with np.load(a.pool / "design.npz", allow_pickle=False) as design:

            def reveal(v):
                return np.load(a.pool / f"{v}.npy", allow_pickle=False)

            result = survey(
                design["channel"],
                design["cost"],
                reveal,
                a.budget,
                a.method,
                a.seed,
                a.price,
                bias=a.bias,
            )
        (a.out / "decision.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
