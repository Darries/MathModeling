"""Compare Q4 candidates at illustrative terminal reserve requirements."""

import csv
from collections import defaultdict
from itertools import product
from pathlib import Path
import sys


KEY_FIELDS = ("person", "location", "mass_kg", "policy", "reserve", "multiplier",
              "fatigue_trigger", "ramp_boost_W")
FIRST_LIMITS = {"battery_depleted", "fatigue_limit", "simultaneous"}


def summarize(rows):
    pairs = defaultdict(list)
    for row in rows:
        pairs[tuple(row[field] for field in KEY_FIELDS)].append(row)
    for key, pair in pairs.items():
        if len(pair) != 2 or {row["terrain"] for row in pair} != {"T0", "T4"}:
            raise ValueError(f"Expected one T0 and one T4 result for {key}")
        if any(row["stop_reason"] not in FIRST_LIMITS for row in pair):
            continue
        yield {
            **dict(zip(KEY_FIELDS, key)),
            "worst_ascent_m": min(float(row["ascent_m"]) for row in pair),
            "minimum_reserve_pct": min(
                100 * float(row["battery_Wh"]) / float(row["initial_battery_Wh"]) for row in pair
            ),
            "minimum_reserve_Wh": min(float(row["battery_Wh"]) for row in pair),
            **{f'{row["terrain"]}_stop': row["stop_reason"] for row in pair},
        }


def main(directory):
    with (directory / "candidates.csv").open(encoding="utf-8", newline="") as file:
        candidates = list(summarize(csv.DictReader(file)))
    results = []
    for person, location, threshold in product(
        ("tourist", "rescue"), ("waist", "thigh"), (0, 5, 10, 15, 20)
    ):
        eligible = [row for row in candidates if row["person"] == person and row["location"] == location
                    and row["minimum_reserve_pct"] + 1e-9 >= threshold]
        result = {"person": person, "location": location, "reserve_scenario_pct": threshold,
                  "eligible_candidates": len(eligible)}
        if eligible:
            best_ascent = max(row["worst_ascent_m"] for row in eligible)
            tied = [row for row in eligible if best_ascent - row["worst_ascent_m"] <= 1e-6]
            winner = min(tied, key=lambda row: (float(row["mass_kg"]), -row["minimum_reserve_pct"]))
            result.update(winner)
        results.append(result)
    columns = list(dict.fromkeys(key for row in results for key in row))
    with (directory / "reserve-sensitivity.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
