"""Report tested saving and reachability boundaries without extrapolating."""

import csv
from collections import defaultdict
from pathlib import Path
import sys

from common_path_benefit import read_rows


def summarize(rows):
    grouped = defaultdict(list)
    for row in rows:
        desired = .99 if row["candidate_id"] == "rescue_primary" else 1.
        if float(row["checkpoint_fraction"]) == desired:
            grouped[row["candidate_id"], float(row["dt_s"]), float(row["shift_pp"])].append(row)
    output = []
    for (candidate, dt, shift), pair in sorted(grouped.items()):
        routes = {row["case_id"].split("-")[1]: row for row in pair}
        if len(pair) != 2 or set(routes) != {"T0", "T4"}:
            raise ValueError(f"Incomplete route pair: {candidate}, {dt}, {shift}")
        savings = [float(row["saving_pct"]) for row in pair if row["saving_pct"]]
        reserves = [float(row["battery_margin_Wh"]) for row in pair if row["battery_margin_Wh"]]
        fatigue = [float(row["fatigue_margin"]) for row in pair if row["fatigue_margin"]]
        passed = all(r["status"] == "reserve_pass_fatigue_limit_not_reached" for r in pair)
        output.append(dict(candidate_id=candidate, dt_s=dt, shift_pp=shift,
                           checkpoint_fraction=pair[0]["checkpoint_fraction"],
                           both_checkpoints_reached=all(r["reached"] == "True" for r in pair),
                           both_pass_arrival_checks=passed,
                           worst_saving_pct=min(savings) if len(savings) == 2 else None,
                           positive_saving_both=(min(savings)>0) if len(savings) == 2 else None,
                           min_battery_margin_Wh=min(reserves) if len(reserves) == 2 else None,
                           min_fatigue_margin=min(fatigue) if len(fatigue) == 2 else None,
                           T0_status=routes["T0"]["status"], T4_status=routes["T4"]["status"],
                           T0_saving_pct=routes["T0"]["saving_pct"], T4_saving_pct=routes["T4"]["saving_pct"],
                           T0_short_m=max(0., float(routes["T0"]["checkpoint_m"])-float(routes["T0"]["route_stop_distance_m"])),
                           T4_short_m=max(0., float(routes["T4"]["checkpoint_m"])-float(routes["T4"]["route_stop_distance_m"]))))
    return output


def main(directory, half_step=False):
    files = ("gait-metabolic-sensitivity.csv", "gait-metabolic-fine-sweep.csv")
    if half_step:
        files += ("gait-metabolic-half-step.csv",)
    pairs = summarize([row for name in files for row in read_rows(directory/name)])
    assert len(pairs) == (54 if half_step else 42)
    name = "gait-metabolic-half-step-summary.csv" if half_step else "gait-metabolic-fine-sweep-summary.csv"
    with (directory/name).open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=pairs[0])
        writer.writeheader()
        writer.writerows(pairs)


if __name__ == "__main__":
    main(Path(sys.argv[1]), half_step="--half-step" in sys.argv[2:])
