"""Match recorded gait events and calculate timing errors."""

from collections import Counter
from math import isfinite
from typing import Callable, Mapping


def _observed(intervals, start, end):
    for left, right in sorted(intervals):
        if left > start:
            break
        start = max(start, right)
        if start >= end:
            return True
    return False


def _match_events(config, *, observed=False):
    """Use a request-relative window in seconds for unlabelled onset events."""
    events = config["events"]
    left, right = config["window_s"]
    if not (isfinite(left) and isfinite(right) and 0 <= left < right):
        raise ValueError("window_s must contain increasing nonnegative offsets")
    by_id = {(e["run_id"], e["event_id"]): e for e in events}
    if len(by_id) != len(events) or any(not isfinite(e["time_s"]) for e in events):
        raise ValueError("Events require unique IDs within a run and finite times")
    contacts = {}
    onsets = []
    requests = []
    for event in events:
        kind = event["event_type"]
        if kind == "foot_contact":
            contacts.setdefault((event["run_id"], event["side"]), []).append(event)
        elif kind == "assist_request":
            requests.append(event)
        elif kind == "assist_onset":
            if observed and (
                event.get("source_type") != "execution_feedback"
                or not isinstance(event.get("source_id"), str)
                or not event["source_id"].strip()
            ):
                raise ValueError("Observed onset requires execution_feedback and a source_id")
            onsets.append(event)
    following = {}
    for group in contacts.values():
        group.sort(key=lambda event: event["time_s"])
        for first, second in zip(group, group[1:]):
            following[first["run_id"], first["event_id"]] = second

    def stream(event):
        return event["run_id"], event["side"], event["joint"]

    candidates = {}
    for request in requests:
        key = request["run_id"], request["event_id"]
        start = request["time_s"] + left
        end = request["time_s"] + right
        explicit = [e for e in onsets if e["run_id"] == key[0] and e.get("request_id") == key[1]]
        candidates[key] = explicit or [
            e for e in onsets
            if not e.get("request_id") and stream(e) == stream(request)
            and start <= e["time_s"] <= end
        ]
    claims = Counter((e["run_id"], e["event_id"]) for group in candidates.values() for e in group)
    coverage = {}
    for row in config["observation_intervals"]:
        if row["quality_status"] == "valid":
            coverage.setdefault(stream(row), []).append((row["start_s"], row["end_s"]))
    refs = config["references"]
    rows = []
    requested_contacts = set()
    for request in requests:
        key = request["run_id"], request["event_id"]
        contact_key = key[0], request["target_contact_id"]
        contact = by_id.get(contact_key)
        following_contact = following.get(contact_key)
        matches = candidates[key]
        row = {**request, "assist_onset_id": None, "actual_phase": None,
               "phase_error_pp": None, "delay_s": None, "reference_phase": None,
               "reference_source_id": None}
        valid_contact = (
            contact is not None and contact["event_type"] == "foot_contact"
            and contact["side"] == request["side"]
        )
        if valid_contact:
            requested_contacts.add(contact_key)
        if (not valid_contact or following_contact is None
                or following_contact["time_s"] <= contact["time_s"]):
            row["status"] = "missing_observation"
        elif len(matches) > 1 or any(claims[e["run_id"], e["event_id"]] > 1 for e in matches):
            row["status"] = "ambiguous"
        elif not matches:
            valid = _observed(coverage.get(stream(request), []), request["time_s"] + left,
                              request["time_s"] + right)
            row["status"] = "missed_trigger" if valid else "missing_observation"
        else:
            onset = matches[0]
            if stream(onset) != stream(request) or onset["time_s"] < request["time_s"]:
                row["status"] = "ambiguous"
            else:
                duration = following_contact["time_s"] - contact["time_s"]
                phase = (onset["time_s"] - contact["time_s"]) / duration
                reference = refs.get(request.get("reference_id"))
                row.update(assist_onset_id=onset["event_id"], actual_phase=phase,
                           crosses_segment=any(contact.get(field) != following_contact.get(field)
                                               for field in ("cycle_index", "segment_index")),
                           status="matched" if 0 <= phase < 1 else "cross_cycle")
                if observed:
                    start, end = request["time_s"] + left, request["time_s"] + right
                    timing = ("before_window" if onset["time_s"] < start
                              else "after_window" if onset["time_s"] > end else "within_window")
                    row["window_status"] = timing
                    if row["status"] == "matched" and timing != "within_window":
                        row["status"] = "out_of_window"
                if reference is not None:
                    target = reference["phase"]
                    if not 0 <= target < 1:
                        raise ValueError("Reference phase must lie in [0, 1)")
                    row.update(reference_phase=target, reference_source_id=reference["source_id"],
                               delay_s=(phase - target) * duration)
                    if 0 <= phase < 1:
                        row["phase_error_pp"] = 100 * ((phase - target + 0.5) % 1 - 0.5)
                        if observed:
                            row["phase_wrapped"] = not -0.5 <= phase - target < 0.5
        rows.append(row)
    for group in contacts.values():
        for contact in group[:-1]:
            if (contact["run_id"], contact["event_id"]) not in requested_contacts:
                rows.append({**contact, "status": "not_requested"})
    return {"cycles": rows, "status_counts": dict(Counter(row["status"] for row in rows))}


def gait_risk(
    trace: Mapping, gait_config: Mapping, *, model: Callable | None = None, observed: bool = False
) -> Mapping:
    """Evaluate timing from independent event records, or use a supplied model."""
    if model is not None:
        return model(trace, gait_config)
    return _match_events(gait_config, observed=observed)
