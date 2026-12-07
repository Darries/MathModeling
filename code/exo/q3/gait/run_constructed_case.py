"""Exercise gait matching against a published, non-repeating Q2 test trajectory."""

import argparse
import csv
import json
import sys
from math import isclose

def build_case(trajectory):
    first, second, third = trajectory[:3]
    start = float(first["time_s"])
    segment_index = int(first["segment_index"])
    for offset, row in enumerate((first, second, third)):
        if (row["mode"] != "walk" or int(row["segment_index"]) != segment_index
                or not isclose(float(row["time_s"]), start + offset)):
            raise ValueError("Expected three consecutive one-second walking rows in one segment")

    def event(event_id, kind, offset, **fields):
        return dict(run_id="constructed-q2-link", case_id="route_completed",
                    cycle_index=0, segment_index=segment_index, side="left",
                    event_id=event_id, event_type=kind, time_s=start + offset,
                    source_type="constructed", source_id="q3-interface-fixture", **fields)

    events = [event(f"contact-{i}", "foot_contact", i) for i in range(3)]
    for i, onset in enumerate((0.35, 0.45)):
        request_id = f"request-{i}"
        events.append(event(request_id, "assist_request", i + 0.25, joint="ankle",
                            target_contact_id=f"contact-{i}", reference_id="fixture"))
        events.append(event(f"onset-{i}", "assist_onset", i + onset, joint="ankle",
                            request_id=request_id))
    return dict(events=events, window_s=(0, 0.5), observation_intervals=[],
                references={"fixture": {"phase": 0.4, "source_id": "constructed-fixture"}})


def main():
    from interface import gait_risk

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trajectory-source", required=True)
    args = parser.parse_args()
    trajectory = list(csv.DictReader(sys.stdin))
    if len(trajectory) < 3:
        raise ValueError("Expected at least three Q2 trajectory rows on stdin")
    config = build_case(trajectory)
    result = gait_risk({}, config)
    rows = result["cycles"]
    if (result["status_counts"] != {"matched": 2}
            or not all(isclose(row["phase_error_pp"], expected)
                       for row, expected in zip(rows, (-5, 5)))):
        raise RuntimeError("Constructed gait acceptance values did not match")
    print(json.dumps(dict(data_kind="constructed", trajectory_source=args.trajectory_source,
                          inputs=config, result=result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
