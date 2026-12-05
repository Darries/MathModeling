"""Connect the pinned Q3 model to Q4 route coverage and synchronized torque."""

from dataclasses import asdict
from hashlib import sha256
import json
from math import isclose
from runpy import run_path

JOINT_COMMIT = "72852cae922ea465feee82ab006f471c46a8ebad"


def evidence_context_sha256(config, trace, *, candidate_id, case_id, shift, dt, checkpoint):
    """Bind evidence to the effective configuration and the fixed-task trajectory."""
    payload = dict(schema=1, joint_commit=JOINT_COMMIT, candidate_id=candidate_id,
                   case_id=case_id, shift_pp=shift, dt_s=dt, checkpoint_m=checkpoint,
                   config=config, trajectory=trace["trajectory"],
                   final_state=trace["final_state"], stop_reason=trace["stop_reason"])
    serialized = json.dumps(payload, default=asdict, sort_keys=True, separators=(",", ":"))
    return sha256(serialized.encode("utf-8")).hexdigest()


class JointRouteAdapter:
    def __init__(self, folder, threshold, evidence=(), *, literature_constraint=False):
        self.api = run_path(str(folder / "joint_model.py"))
        load = lambda name: json.loads((folder / name).read_text(encoding="utf-8"))
        self.approval = load("joint-cases.json")["mass_scaling_approval"]
        self.sources = {
            "ramp": ("S12-Reznick2021-figshare-v1", load("ramps-5deg-templates.json")["templates"]),
            "stairs": ("S09-Grimmer2023", load("grimmer-2023-templates.json")["templates"]),
        }
        self.conditions = {}
        for kind, (_, templates) in self.sources.items():
            keys = ("path_speed_m_s",) + (("slope_deg",) if kind == "ramp" else ("riser_m", "tread_m"))
            self.conditions[kind] = [
                {"kind": kind, **dict(zip(keys, values))}
                for values in sorted({tuple(template[key] for key in keys) for template in templates})
            ]
        self.threshold = threshold
        self.literature_constraint = literature_constraint
        self.evidence = {}
        for record in evidence:
            key = tuple(record[k] for k in ("candidate_id", "case_id", "shift_pp", "dt_s"))
            key += (record.get("context_sha256"),)
            if key in self.evidence:
                raise ValueError(f"Duplicate joint evidence for {key}")
            self.evidence[key] = record["streams"]
        self.references = {}
        self.transferred = {}

    def transfer_check(self, condition, case):
        """Evaluate a zero-assistance template for advisory stress reporting."""
        from joint_literature_evidence import ramp_curves, staircase_curves

        kind = condition["kind"]
        if kind == "ramp" and not isclose(condition["slope_deg"], 9, abs_tol=1e-8):
            return None
        if kind == "stairs" and (not isclose(condition["tread_m"], .30, abs_tol=1e-8)
                                or not any(isclose(condition["riser_m"], h, abs_tol=1e-8)
                                           for h in (.15, .20))):
            return None
        if kind not in self.sources:
            return None
        person, device = (case["config"][name] for name in ("person", "device"))
        mass = (person["body_mass_kg"], person["carried_load_kg"],
                device["body_mass_kg"] + device["battery_mass_kg"])
        key = kind, condition.get("riser_m"), mass
        if key in self.transferred:
            return self.transferred[key]
        source, templates = self.sources[kind]
        curves = ramp_curves(templates) if kind == "ramp" else staircase_curves(templates, condition["riser_m"])
        peaks = {}
        for _, side, joint, _, _, curve, *_ in curves:
            demand = self.api["scale_template"](curve.tolist(), body_mass_kg=mass[0],
                load_kg=mass[1], device_mass_kg=mass[2], normalization="unloaded_body_mass",
                approval_id=self.approval)
            stream = f"{side}_{joint}_sagittal"
            peaks[stream] = max(peaks.get(stream, 0.), max(map(abs, demand)))
        self.transferred[key] = dict(source_id=source, peak_by_stream_Nm=peaks,
                                     peak_abs_Nm=max(peaks.values()), threshold_Nm=self.threshold)
        return self.transferred[key]

    def reference(self, case, request):
        person, device = (case["config"][key] for key in ("person", "device"))
        device_mass = device["body_mass_kg"] + device["battery_mass_kg"]
        key = person["body_mass_kg"], person["carried_load_kg"], device_mass, tuple(request.items())
        if key in self.references:
            return self.references[key]
        source_id, templates = self.sources[request["kind"]]
        peaks, count = {}, 0
        for template in templates:
            if not self.api["template_domain"](request, {"kind": request["kind"], **template})["supported"]:
                continue
            ramp = request["kind"] == "ramp"
            wave = template["source_x_sagittal_Nm_kg"] if ramp else template["moment_Nm_kg"]
            duration = template["stride_mean_s"] if ramp else template["stride_duration_s"]
            time = [duration*i/(len(wave)-1) for i in range(len(wave))] if ramp else template["time_s"]
            metadata = dict(joint=template["joint"], side=template["side"], plane="sagittal",
                            units="N m", positive_direction="source sagittal X" if ramp
                            else template["positive_direction"])
            demand = self.api["scale_template"](
                wave, body_mass_kg=key[0], load_kg=key[1], device_mass_kg=device_mass,
                normalization="unloaded_body_mass", approval_id=self.approval)
            risk = self.api["joint_risk"](
                time, demand, [0.]*len(time), metadata=metadata, assist_metadata=metadata,
                threshold_Nm=self.threshold, max_gap_s=2*duration/(len(time)-1),
                source_ids=[source_id, self.approval], data_status="assumption_estimate")
            stream = f'{template["side"]}_{template["joint"]}_sagittal'
            peaks[stream] = max(peaks.get(stream, 0.), risk["peak_human_moment_Nm"])
            count += 1
        result = dict(condition=request, source_id=source_id, template_count=count,
                      zero_torque_reference_peak_Nm=peaks)
        self.references[key] = result
        return result

    def assess(self, trace, config, case, *, candidate_id, case_id, shift, dt, checkpoint, state,
               export_context=False):
        covered_end = min(checkpoint, trace["final_state"].distance_m)
        by_segment, matched = {}, 0.
        for row in trace["trajectory"]:
            start = row["start"].distance_m
            if start >= covered_end:
                break
            if row["mode"] != "walk":
                continue
            segment = config.route[row["segment_index"]]
            distance = min(covered_end, row["end"].distance_m) - start
            condition = dict(path_speed_m_s=row["speed_m_s"])
            if segment.kind == "stairs":
                condition.update(kind="stairs", riser_m=segment.riser_m, tread_m=segment.tread_m)
            elif segment.slope_deg > 0:
                condition.update(kind="ramp", slope_deg=segment.slope_deg)
            else:
                condition.update(kind="level" if segment.slope_deg == 0 else "downhill")
            index, speed = row["segment_index"], row["speed_m_s"]
            domain = by_segment.get(index)
            if domain is None:
                geometry_keys = {"ramp": ("slope_deg",), "stairs": ("riser_m", "tread_m")}.get(condition["kind"], ())
                references = [source for source in self.conditions.get(condition["kind"], ())
                              if all(isclose(source[key], condition[key], rel_tol=0., abs_tol=1e-8)
                                     for key in geometry_keys)]
                domain = by_segment[index] = dict(
                    segment_index=index, kind=condition["kind"], distance_m=0., matched_m=0.,
                    min_speed_m_s=speed, max_speed_m_s=speed,
                    same_geometry_reference_conditions=references)
                if self.literature_constraint:
                    domain["literature_constraint"] = self.transfer_check(condition, case)
            domain["distance_m"] += distance
            domain["min_speed_m_s"] = min(speed, domain["min_speed_m_s"])
            domain["max_speed_m_s"] = max(speed, domain["max_speed_m_s"])
            if any(abs(speed - source["path_speed_m_s"]) <= 1e-8
                   for source in domain["same_geometry_reference_conditions"]):
                matched += distance
                domain["matched_m"] += distance
        domains = list(by_segment.values())
        for domain in domains:
            domain["zero_torque_literature_references"] = [
                self.reference(case, source) for source in domain.pop("same_geometry_reference_conditions")]

        streams = {}
        context_hash = None
        if (self.evidence or export_context) and state["reached"]:
            context_hash = evidence_context_sha256(
                config, trace, candidate_id=candidate_id, case_id=case_id,
                shift=shift, dt=dt, checkpoint=checkpoint)
        key = (candidate_id, case_id, shift, dt, context_hash)
        # Legacy or mismatched evidence stays pending, even at the same arrival time.
        matched_evidence = self.evidence.get(key, {}) if context_hash is not None else {}
        for stream, record in matched_evidence.items():
            time = record["time_s"]
            meta = record["metadata"]
            expected = f'{meta["side"]}_{meta["joint"]}_{meta["plane"]}'
            if stream != expected or not isclose(time[0], 0., abs_tol=1e-8):
                raise ValueError(f"Joint stream or origin mismatch: {stream}")
            if not isclose(time[-1], state["arrival_time_s"], rel_tol=0., abs_tol=1e-7):
                continue
            kind = record["evidence_kind"]
            if kind not in {"observed", "approved_scenario"}:
                continue
            risk = self.api["joint_risk"](
                time, record["demand_Nm"], record["assist_Nm"], metadata=meta,
                assist_metadata=record["assist_metadata"], threshold_Nm=self.threshold,
                max_gap_s=record["max_gap_s"], source_ids=[record["source_id"]],
                data_status="measured_inverse_dynamics" if kind == "observed" else "assumption_estimate")
            streams[stream] = dict(candidate_id=candidate_id, case_id=case_id, coverage_start_m=0,
                                   coverage_end_m=checkpoint, evidence_kind=kind,
                                   source_id=record["source_id"], peak_abs_Nm=risk["peak_human_moment_Nm"],
                                   peak_excess_Nm=risk["peak_excess_Nm"],
                                   exceedance_duration_s=risk["exceedance_duration_s"])
        return dict(template_matched_m=matched, route_prefix_walked_m=covered_end,
                    evidence_context_sha256=context_hash,
                    domains=domains, streams=streams, literature_constraint_enabled=self.literature_constraint)
