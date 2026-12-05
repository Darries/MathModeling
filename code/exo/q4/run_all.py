"""Run Q4 in a clean results directory, with auditable subprocess records."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODULES = ("m0","q42","q43","q44","q45","q46","validate")
JOINT_GATE_MODULE = "joint_gate"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--module",choices=("all",*MODULES,JOINT_GATE_MODULE),default="all")
    parser.add_argument("--seeds",default="11,29,47")
    parser.add_argument("--baseline",type=Path,default=ROOT/"results/exo/q4/EXO-Q4-001_2026-12-04")
    parser.add_argument("--economics",type=Path,default=HERE/"economics.yaml")
    parser.add_argument("--deployment",type=Path,default=HERE/"deployment.json")
    parser.add_argument("--operations",type=Path,default=HERE/"operations.json")
    parser.add_argument("--upstream",type=Path,help="Use this run as upstream inputs for a single-module run")
    args=parser.parse_args()
    seeds=tuple(map(int,args.seeds.split(",")))
    if len(set(seeds))!=len(seeds):
        parser.error("Use distinct integer seeds")
    out=args.output.resolve()
    upstream=args.upstream.resolve() if args.upstream else out
    if args.module=="all" and args.upstream:
        parser.error("Complete runs use only their fresh downstream outputs")
    if args.module==JOINT_GATE_MODULE and not args.upstream:
        parser.error("The joint gate requires --upstream pointing to a completed Q4.2 grid")
    out.mkdir(parents=True,exist_ok=False)
    logs=out/"logs"
    logs.mkdir()
    config=out/"configuration"
    config.mkdir()
    import shutil
    import importlib.metadata as metadata
    settings={}
    for label,filename in (("economics",args.economics),("deployment",args.deployment),("operations",args.operations)):
        file=config/f"{label}{'.yaml' if label=='economics' else '.json'}"
        shutil.copy2(filename,file)
        settings[label]=file
    baseline=args.baseline.resolve()
    records=[]
    env=dict(os.environ,PYTHONHASHSEED="0")

    def job(label, script, *values):
        command=[sys.executable,"-B",str(HERE/script),*map(str,values)]
        started=datetime.now(timezone.utc).isoformat()
        clock=perf_counter()
        logfile=logs/f"{label}.log"
        with logfile.open("x",encoding="utf-8") as f:
            result=subprocess.run(command,cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT)
        record=dict(label=label,command=command,started_utc=started,elapsed_s=perf_counter()-clock,
                    status="passed" if result.returncode==0 else "failed",returncode=result.returncode,
                    log=str(logfile.relative_to(out)))
        records.append(record)
        print(label,record["status"],round(record["elapsed_s"],2),flush=True)
        if result.returncode:
            raise RuntimeError(f"{label} failed; inspect {logfile}")

    def parallel(*tasks):
        with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            futures=[pool.submit(job,*task) for task in tasks]
            for future in futures:
                future.result()

    def m0():
        (out/"m0").mkdir()
        parallel(("m0_acceptance","test_simulation.py","-v"),
                 ("shared_legacy_tests","test_simulation.py","--legacy-tests"),
                 ("m0_benchmark","test_simulation.py","--benchmark",out/"m0/benchmark.json"))

    def q42():
        seed_arg=",".join(map(str,seeds))
        (out/"q42").mkdir()
        parallel(("q42_tourist","joint_optimization.py",baseline,out/"q42/tourist","tourist",seed_arg),
                 ("q42_rescue","joint_optimization.py",baseline,out/"q42/rescue","rescue",seed_arg),
                 ("q42_control_sweep","joint_optimization.py",baseline,out/"q42","--single-control-sweep"))
        parallel(*[(f"q42_figures_{group}","plot_joint_optimization.py",out/f"q42/{group}")
                   for group in ("tourist","rescue")])
        parallel(*[(f"q42_diagnostic_{group}","plot_joint_optimization.py",out/f"q42/{group}","--diagnostic")
                   for group in ("tourist","rescue")])

    def q43():
        job("q43_comparison","compare_joint_solvers.py",upstream/"q42",out/"q43")
        job("q43_figures","plot_solver_comparison.py",out/"q43")

    def q44():
        job("q44_lifecycle","lifecycle_economics.py",settings["economics"],baseline,upstream/"q42",out/"q44")
        job("q44_figures","plot_lifecycle_economics.py",out/"q44")

    def q45():
        job("q45_compatibility","deployment_routes.py",settings["deployment"],upstream/"q42",upstream/"q44",out/"q45",baseline)
        job("q45_milp","deployment_milp.py",out/"q45")
        job("q45_figures","plot_deployment.py",out/"q45")

    def q46():
        job("q46_operations","operations.py",settings["operations"],upstream/"q42",upstream/"q45",out/"q46")
        job("q46_figures","plot_operations.py",out/"q46")

    def validate():
        job("cross_module_validation","validate_pipeline.py",upstream,out/"validation.json")

    def joint_gate():
        job("joint_evidence_audit","screen_literature_constraint.py",upstream/"q42",out/"joint_gate")

    stages=dict(m0=m0,q42=q42,q43=q43,q44=q44,q45=q45,q46=q46,validate=validate,joint_gate=joint_gate)
    status="failed"
    try:
        for stage in MODULES if args.module=="all" else (args.module,):
            stages[stage]()
        status="passed"
    finally:
        (out/"run_manifest.json").write_text(json.dumps(dict(
            status=status,module=args.module,seeds=seeds,baseline=str(baseline),upstream=str(upstream),
            python=platform.python_version(),packages={k:metadata.version(k) for k in ("numpy","scipy","matplotlib")},
            settings_sha256={k:digest(p) for k,p in settings.items()},
            baseline_sha256=digest(baseline/"common-path-benefit-10pct.csv"),
            code_sha256={p.relative_to(HERE).as_posix():digest(p) for p in sorted(HERE.rglob("*"))
                         if p.is_file() and p.suffix in (".py",".json",".yaml")},
            jobs=records,output_sha256={p.relative_to(out).as_posix():digest(p)
                for p in sorted(out.rglob("*")) if p.is_file()}),ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
