import argparse
import csv
import json
import re
import sys
from pathlib import Path


def score(log, bank):
    if (log["version"] != bank["version"] or log["arm"] not in ("card", "guided")
            or not re.fullmatch(r"[a-f0-9]{32}", log["run"])):
        raise ValueError("Unknown study version, arm or run")
    answers = log["answers"]
    tasks = bank["practice"] + bank["test"]
    if len(answers) > len(tasks) or (log["complete"] and len(answers) != len(tasks)):
        raise ValueError("Invalid completion state")
    correct = false_accept = deferred = amended = seconds_ms = attempted = 0
    for i, (a, q) in enumerate(zip(answers, tasks)):
        action = a["action"]
        if (a["id"] != q["id"] or action not in ("keep", "revise", "defer")
                or type(a["time_ms"]) is not int or a["time_ms"] < 0):
            raise ValueError("Invalid answer sequence")
        if i < len(bank["practice"]):
            continue
        valid = q["id"] == q["evidence_id"] and None not in q["evidence"]
        expected = "defer"
        if valid:
            gap = max(abs(x-y) for x, y in zip(q["model"], q["evidence"]))
            expected = "keep" if gap <= bank["tolerance"] else "revise"
        ok = action == expected and (action != "revise" or a["dimensions_mm"] == q["evidence"])
        correct += int(ok)
        false_accept += int(not valid and action != "defer")
        deferred += int(expected == "defer" and ok)
        amended += int(expected == "revise" and ok)
        seconds_ms += a["time_ms"]
        attempted += 1
    return dict(run=log["run"], arm=log["arm"], complete=log["complete"],
                attempted=attempted, correct_of_six=correct, unsupported_release=false_accept,
                valid_revisions=amended, correct_referrals=deferred, active_seconds=seconds_ms/1000,
                passed=log["complete"] and correct >= 5 and deferred == 2 and amended == 2)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("logs", nargs="+", type=Path)
    args = p.parse_args()
    bank = json.loads(Path(__file__).with_name("novice-bank.json").read_text())
    rows = [score(json.loads(f.read_text(encoding="utf-8-sig")), bank) for f in args.logs]
    if len({row["run"] for row in rows}) != len(rows):
        p.error("Multiple exports for the same run; retain its last export")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
