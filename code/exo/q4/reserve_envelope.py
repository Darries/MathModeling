"""Replay tested candidates and measure attainable ascent at battery reserves."""

import csv
from dataclasses import fields
import io
from itertools import groupby
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from interface import evaluate_candidate
from search_candidates import COMMIT, Candidate, FIRST_LIMITS, assemble

LEVELS = (("pct", 0), ("pct", 5), ("pct", 10), ("pct", 15), ("pct", 20),
          ("Wh", 20), ("Wh", 40), ("Wh", 60))


def reachable(trace, reserve_Wh):
    """Use the first reserve crossing, or the original terminal state if earlier."""
    for step in trace["trajectory"]:
        start, end = step["start"], step["end"]
        if end.battery_Wh <= reserve_Wh:
            used_Wh = start.battery_Wh - end.battery_Wh
            fraction = (start.battery_Wh - reserve_Wh) / used_Wh if used_Wh else 0
            assert -1e-10 <= fraction <= 1 + 1e-10
            return (start.ascent_m + fraction * (end.ascent_m - start.ascent_m),
                    reserve_Wh, "reserve" if reserve_Wh else trace["stop_reason"])
    final = trace["final_state"]
    return final.ascent_m, final.battery_Wh, trace["stop_reason"]


def replay(directory, load_case, simulate_route):
    with (directory / "candidates.csv").open(encoding="utf-8", newline="") as file:
        source = list(csv.DictReader(file))
    records = []
    for row in source:
        if row["stop_reason"] not in FIRST_LIMITS:
            continue
        candidate = Candidate(**{field.name: (row[field.name] if field.name in ("location", "policy")
                                              else float(row[field.name]))
                                 for field in fields(Candidate)})
        case, policy = assemble(load_case(row["case_id"]), candidate, load_case)
        trace, _ = evaluate_candidate(case=case, simulate_route=simulate_route, assess=lambda r: r["summary"],
                                      dt_s=float(row["dt_s"]), assistance_policy=policy)
        assert trace["stop_reason"] == row["stop_reason"]
        assert abs(trace["final_state"].ascent_m - float(row["ascent_m"])) < 1e-6
        initial = float(row["initial_battery_Wh"])
        new = []
        for unit, target in LEVELS:
            floor = initial * target / 100 if unit == "pct" else target
            ascent, remaining, event = reachable(trace, floor)
            assert remaining >= floor - 1e-8
            assert ascent <= float(row["ascent_m"]) + 1e-8
            new.append(dict(person=row["person"], terrain=row["terrain"], case_id=row["case_id"],
                            candidate_id=str(candidate), location=candidate.location,
                            mass_kg=candidate.mass_kg, policy=candidate.policy, reserve_unit=unit,
                            reserve_target=target, ascent_m=ascent, remaining_Wh=remaining,
                            limiting_event=event, case_sha256=row["case_sha256"]))
        for unit in ("pct", "Wh"):
            sequence = [item["ascent_m"] for item in new if item["reserve_unit"] == unit]
            assert all(b <= a + 1e-8 for a, b in zip(sequence, sequence[1:]))
        records.extend(new)

    def candidate_key(row):
        return row["person"], row["location"], row["reserve_unit"], row["reserve_target"], row["candidate_id"]

    ranked = []
    for key, group in groupby(sorted(records, key=candidate_key), key=candidate_key):
        pair = list(group)
        if {r["terrain"] for r in pair} != {"T0", "T4"}:
            raise ValueError(f"Incomplete route pair for {key}")
        result = {k: v for k, v in pair[0].items() if k not in
                  {"terrain", "case_id", "ascent_m", "remaining_Wh", "limiting_event", "case_sha256"}}
        result["worst_ascent_m"] = min(r["ascent_m"] for r in pair)
        ranked.append(result)
    best = []
    for _, group in groupby(ranked, key=lambda r: tuple(r[key] for key in
                            ("person", "location", "reserve_unit", "reserve_target"))):
        candidates = list(group)
        ascent = max(r["worst_ascent_m"] for r in candidates)
        best.append(min((r for r in candidates if ascent - r["worst_ascent_m"] <= 1e-6),
                        key=lambda r: r["mass_kg"]))
    for name, rows in (("reserve-envelope.csv", records), ("reserve-envelope-best.csv", best)):
        with (directory / name).open("x", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


def main():
    directory = Path(sys.argv[1])
    archive = subprocess.check_output(["git", "archive", "--format=zip", COMMIT, "code/exo/q1", "code/exo/q2"])
    with tempfile.TemporaryDirectory(prefix="exo-envelope-", dir=Path.cwd()) as workspace:
        zipfile.ZipFile(io.BytesIO(archive)).extractall(workspace)
        sys.path.insert(0, str(Path(workspace) / "code/exo/q2"))
        from route_api import load_case, simulate_route
        replay(directory, load_case, simulate_route)


if __name__ == "__main__":
    main()
