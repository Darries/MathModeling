"""Recompute an external gross group-mean comparison using transcribed inputs.

Standard library only. No fitting, paper downloading, or raw-person inference.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from energy_model import energy_model

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
if args.output.exists():
    raise FileExistsError("Use a fresh directory")
source=Path(__file__).with_name("published-means.json")
data=json.loads(source.read_text(encoding="utf-8"))
rows=[]
for ref in data["rows"]:
    p=energy_model({"body_mass_kg":65,"carried_load_kg":0},
        {"kind":"ramp","slope_deg":ref["angle_deg"],"terrain_factor":1},
        {"value_m_s":ref["speed_m_s"],"convention":"path"},
        {"mode":"none"},{"mechanical_W":0},{"feedback":"none","state":0})
    pred=p.P_met_W/65
    rows.append(dict(ref,Pandolf_W_kg=pred,
        signed_percent_difference=100*(pred/ref["gross_W_kg_reference"]-1),domain_status=p.domain_status))
summary={}
for study in ("Giovanelli2016","Ortiz2017"):
    selected=[r for r in rows if r["study"]==study and r["included_in_group_summary"]]
    summary[study]=dict(conditions=len(selected),mean_absolute_percent_difference=
                       sum(abs(r["signed_percent_difference"]) for r in selected)/len(selected))
args.output.mkdir(parents=True)
with (args.output/"comparison.csv").open("w",newline="",encoding="utf-8") as stream:
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows)
(args.output/"report.json").write_text(json.dumps(dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    summary=summary,scope="unloaded gross published condition means; no fitted coefficients or individual-error estimate",
    normalizer="65 kg cancels for L=0; it is not the measured cohort mass"),indent=2),encoding="utf-8")
print(json.dumps(summary))
