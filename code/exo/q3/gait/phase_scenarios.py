"""Run explicitly constructed early/late timing scenarios on Q2 walking windows."""

from copy import deepcopy
import csv
import json
from math import isclose
from pathlib import Path
import sys

from interface import gait_risk


def main(directory):
    evidence = json.loads((directory / "handoff-replay.json").read_text(encoding="utf-8"))
    rows = []
    for case in evidence["cases"]:
        for window in case["risks"]["gait"]["windows"]:
            for shift_pp in (-15, -10, -5, 0, 5, 10, 15):
                config = deepcopy(window["inputs"])
                events = {event["event_id"]: event for event in config["events"]}
                contacts = sorted((event["time_s"] for event in events.values()
                                   if event["event_type"] == "foot_contact"))
                for onset in (event for event in events.values() if event["event_type"] == "assist_onset"):
                    request = events[onset["request_id"]]
                    start = events[request["target_contact_id"]]["time_s"]
                    length = contacts[contacts.index(start)+1]-start
                    reference = config["references"][request["reference_id"]]["phase"]
                    onset["time_s"] = start + length * (reference + shift_pp/100)
                    assert onset["time_s"] >= request["time_s"]
                    onset.pop("interval_index", None)
                result = gait_risk({}, config)
                for cycle in result["cycles"]:
                    assert cycle["status"] == "matched"
                    assert isclose(cycle["phase_error_pp"], shift_pp, abs_tol=1e-8)
                    rows.append(dict(case_id=case["case_id"], terrain=window["terrain"],
                                     cycle_index=cycle["cycle_index"], segment_index=cycle["segment_index"],
                                     request_id=cycle["event_id"], assist_onset_s=events[cycle["assist_onset_id"]]["time_s"],
                                     constructed_shift_pp=shift_pp, fitted_phase_error_pp=cycle["phase_error_pp"],
                                     data_kind="constructed", additional_metabolic_J=None))
    with (directory / "gait-phase-scenarios.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
