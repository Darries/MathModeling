"""Illustrative steady-state fleet sizing by demand period; standard library."""

import csv
import json
from math import ceil
from pathlib import Path
import sys


def calculate(fleet, periods, base_hours, probability, event_hours, event_cost,
              price, variable_cost, fixed_unit_day):
    cycle = base_hours + probability * event_hours
    demand = sum(hours * arrivals for hours, arrivals in periods)
    served = sum(hours * min(arrivals, fleet / cycle) for hours, arrivals in periods)
    events = served * probability
    cost = fleet * fixed_unit_day + served * variable_cost + events * event_cost
    return dict(demand=demand, served=served, unmet=demand-served, expected_events=events,
                event_device_hours=events*event_hours, total_cost=cost,
                break_even_price=cost/served if served else None,
                daily_operating_surplus=served*price-cost,
                fleet_for_peak=ceil(max((arrivals for hours, arrivals in periods if hours > 0),
                                        default=0.)*cycle))


def main(source, output):
    q4 = json.loads(source.read_text(encoding="utf-8"))
    continuation = {}
    for row in q4["continuations"]:
        if row["dt_s"] != .25 or row["shift_pp"] not in (0, 5, 6):
            continue
        state = row["fine"]["branches"]["powered_off_worn"]["end_state"]
        continuation.setdefault(row["candidate_id"], []).append(dict(
            distance_m=state["distance_m"], time_s=state["time_s"], fatigue=state["fatigue"],
            reached_platform=row.get("reached_platform",
                                     row["fine"]["branches"]["powered_off_worn"]["stop_reason"] == "route_completed")))
    # Explicit business assumptions. The two strata bundle starting charge,
    # use intensity and dispatch policy; rates are inputs, not fitted frequencies.
    exposure = {"controlled": (.10, .005, .05), "reference": (.25, .01, .10),
                "stressed": (.50, .02, .18)}
    profiles = {"lower": [(4, 3), (4, 6)], "reference": [(4, 6), (4, 12)],
                "higher": [(4, 9), (4, 18)]}
    rows = []
    for candidate, events in sorted(continuation.items()):
        assert len(events) == 3
        max_time_h = max(event["time_s"] for event in events)/3600
        routine = max_time_h + .25, 25
        recovery = 1.5, 100
        if any(not event["reached_platform"] for event in events):
            routine = max(routine[0], recovery[0]), recovery[1]
        response = {"current_q3_plus_handling": routine, "hypothetical_recovery": recovery}
        for traffic, periods in profiles.items():
            for policy, (exposed_share, healthy_rate, exposed_rate) in exposure.items():
                rate = (1-exposed_share)*healthy_rate + exposed_share*exposed_rate
                for response_name, (hours, cost) in response.items():
                    for fleet in range(1, 61):
                        metrics = calculate(fleet, periods, 2.5, rate, hours, cost, 40, 5, 12)
                        rows.append(dict(candidate=candidate, traffic=traffic, exposure=policy,
                                         response=response_name, fleet=fleet, event_probability=rate,
                                         event_extra_hours=hours, event_cost=cost, **metrics))
    output.mkdir(exist_ok=False)
    with (output/"scenarios.csv").open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    with (output/"inputs.json").open("x", encoding="utf-8") as f:
        json.dump(dict(q3_source=str(source), q3_continuation=continuation, demand_periods_hours_and_arrivals_h=profiles,
                       exposure_share_and_conditional_rates=exposure, baseline_cycle_h=2.5,
                       price_CNY=40, variable_CNY=5, fixed_CNY_device_day=12,
                       extra_handling_h=.25, normal_event_cost_CNY=25,
                       hypothetical_recovery_hours_and_CNY=[1.5, 100]), f, indent=2)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:3]))
