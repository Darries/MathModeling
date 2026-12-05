"""Render the English Q4 report from the verified CSV exports."""

import json
import os
from pathlib import Path
import sys

from lifecycle_economics import read


def render(run, output, validation_file=None):
    def link(path, label):
        assert (run/path).exists(), path
        return f"[{label}]({Path(os.path.relpath(run/path,output.parent)).as_posix()})"

    def table(headers, rows):
        lines=[headers,["---"]*len(headers),*rows]
        return "\n".join("| "+" | ".join(map(str,r))+" |" for r in lines)

    def n(r,k,places=2):
        return f"{float(r[k]):,.{places}f}" if r.get(k) not in ("",None) else "—"

    validation_file=validation_file or run/"validation.json"
    check=json.loads(validation_file.read_text())
    assert check["status"]=="passed"
    parts=["# Q4 Experiment Report","## Verification and scope",
           "The clean run verified energy and time units, finite-grid nondominance, exact nested equality, "
           "lifecycle cost reconciliation, integer fleet constraints and pack restoration. "+
           link("m0/benchmark.json","M0 replay")+" · "+
           f'[Verification record]({Path(os.path.relpath(validation_file,output.parent)).as_posix()})']
    designs=[]
    coverage=[]
    for person in ("tourist","rescue"):
        grid=read(run/f"q42/{person}/joint_search_results.csv")
        front=read(run/f"q42/{person}/pareto_front.csv")
        coverage.append(f'{person}: {len(front)} nondominated configurations from {len(grid)} tested')
        for r in read(run/f"q42/{person}/representative_designs.csv"):
            designs.append((person.title(),r["role"],n(r,"mass_kg",4),n(r,"nominal_Wh"),r["strategy"],
                            n(r,"saving_pct",4),n(r,"height_m"),r["certified"]))
    parts+=["## Joint Optimization Results",
            "**Table 1. Representative battery and assistance configurations, 0.25 s replay.**",
            table(("Group","Role","Battery (kg)","Capacity (Wh)","Policy","Minimum savings (%)","Minimum ascent (m)","Certified"),designs),
            link("q42/tourist/representative_designs.csv","Tourist replay table")+" · "+
            link("q42/rescue/representative_designs.csv","Rescue replay table"),
            "; ".join(coverage)+". Seeded NSGA-II was compared with enumeration of the same finite domain. The third objective is a "
            "battery-use proxy. Synchronized joint evidence and a validated aggregate risk score remain unavailable. "+
            link("q42/tourist/optimization_convergence.csv","Tourist seed results")+" · "+
            link("q42/rescue/optimization_convergence.csv","Rescue seed results"),
            "**Figure 1. Tourist conditional Pareto front and objective projections.** "+
            link("q42/tourist/figures/pareto-diagnostic.svg","Figure 1"),
            "## Comparison with Hierarchical Optimization",
            "**Table 2. Utility under the common query budget and at search termination.**",
            table(("Group","Regime","Method","Utility J","Gap to finite-grid optimum"),[
                (r["person"],r["regime"],r["method"],n(r,"J",6),n(r,"gap",6))
                for r in read(run/"q43/optimization_comparison.csv")]),
            link("q43/optimization_comparison.csv","Utility comparison table"),
            "Exact nesting and joint search agree on a common feasible grid. Limited-query rankings are dependent "
            "on visit order. Measured times are cached-search times; equivalent M0 calls are reported separately. "+
            link("q43/computational_cost.csv","Computational effort")+" · "+link("q43/normalization.json","Normalization"),
            "**Figure 2. Tourist utility surface and incumbent utility along the search paths.** "+
            link("q43/figures/tourist-surface-and-search.svg","Figure 2"),
            "## Life-Cycle Cost–Benefit Analysis",
            "**Table 3. Annual costs and service benefits at reference utilization.**"]
    reference=json.loads((run/"q44/economics.yaml").read_text())["reference_utilization"]
    economic_rows=[r for r in read(run/"q44/cost_benefit_comparison.csv")
                   if r["scenario"]=="reference" and float(r["utilization_setting"])==reference]
    economical=min((r for r in economic_rows if r["person"]=="tourist"),key=lambda r:float(r["annual_cost_CNY"]))
    parts+=[
        table(("Design","Services/year","Cost (CNY/year)","Energy saved (kJ/service)","Net (CNY/year)"),[
             (r["design"],r["modeled_services"],n(r,"annual_cost_CNY"),n(r,"per_service_savings_kJ"),n(r,"annual_net_CNY"))
             for r in economic_rows]),
        link("q44/cost_benefit_comparison.csv","Cost and benefit table"),
        f'The lowest annual tourist cost at reference utilization is CNY {n(economical,"annual_cost_CNY")} for '
        f'{economical["design"]}. The ledger separates the initial battery from replacements. Cycling allocation is included once. '
        "Metabolic benefits are measured in energy units; rescue readiness does not earn rental revenue. "+
        link("q44/life_cycle_costs.csv","Lifecycle ledger")+" · "+link("q44/break_even_analysis.csv","Break-even table"),
        "**Figure 3. Equivalent annual cost by component.** "+link("q44/figures/lifecycle-cost-components.svg","Figure 3"),
        "## Optimal Fleet Configuration",
        "**Table 4. Reference profit, physical-benefit endpoint and certified admission.**",
        table(("Experiment","Solver status","Units","Services/year","Net (CNY/year)","Saved energy (MJ/year)"),[
            (r["experiment"],r["status"],n(r,"total_units",0),n(r,"annual_service",0),n(r,"net_CNY"),n(r,"benefit_MJ"))
            for r in read(run/"q45/experiment_status.csv")
            if r["experiment"] in ("certified_admission","reference_mix","epsilon_1")]),
        "Acquisition and feasible daily schedules are integer-valued. Rescue resources are reserved. Certified "
        "admission is reported separately; an infeasible result has no allocated fleet. "+
        link("q45/experiment_status.csv","Solver statuses")+" · "+link("q45/optimal_fleet_configuration.csv","Fleet composition"),
        "**Figure 4. Annual profit and physical-benefit trade-off.** "+link("q45/figures/profit-physical-benefit.svg","Figure 4"),
        "## Operational and Maintenance Strategies",
        "**Table 5. Best annual-net plan in each tested charging mode.**",
    ]
    ops=read(run/"q46/charging_vs_swapping.csv")
    modes=[max((r for r in ops if r["mode"]==m),key=lambda r:float(r["annual_net_CNY"])) for m in ("whole","swap")]
    parts+=[
        table(("Mode","Design","Tourist devices","Chargers","Spare packs","Services/year","Net (CNY/year)"),[
            (r["mode"],r["design"],r["tourist_units"],r["chargers"],r["spares"],r["annual_services"],
             n(r,"annual_net_CNY")) for r in modes]),
        link("q46/charging_vs_swapping.csv","Charging-mode comparison table"),
        f'The swap-minus-whole difference in annual net outcome is CNY '
        f'{float(modes[1]["annual_net_CNY"])-float(modes[0]["annual_net_CNY"]):,.2f}. '
        "Dispatch uses finite plugs and packs and restores pack readiness at the next day boundary. The safety policy "
        "uses a reference-trajectory energy estimate and generates warnings or staff interventions without automatic "
        "assistance changes. "+link("q46/battery_inventory_requirements.csv","Inventory checks")+" · "+
        link("q46/maintenance_policy.csv","Safety-policy outputs"),
        "**Figure 5. Services and annual net outcome by charging mode.** "+link("q46/figures/charge-vs-swap.svg","Figure 5"),
        "## Sensitivity and Robustness Analysis",
        "**Table 6. Best annual-net plan in each deterministic holdout.**",
    ]
    checks=read(run/"q46/robustness_results.csv")
    best=[max((r for r in checks if r["label"]==s),key=lambda r:float(r["annual_net_CNY"]))
          for s in sorted({r["label"] for r in checks})]
    parts+=[
        table(("Holdout","Design","Mode","Tasks completed","Physical violations","Demand served","Net (CNY/year)"),[
            (r["label"],r["design"],r["mode"],f'{r["completed_tasks"]}/{r["tested_tasks"]}',
             r["physical_constraint_failures"],f'{float(r["fill"]):.2%}',n(r,"annual_net_CNY")) for r in best]),
        link("q46/robustness_results.csv","Holdout results table"),
        "One-factor tests perturb the physical and economic inputs separately. Holdouts change terrain and user "
        "state together. Completion proportions describe these tested cases. "+
        link("q46/physical_sensitivity.csv","Physical sensitivity")+" · "+link("q46/economic_sensitivity.csv","Economic sensitivity"),
        "**Figure 6. Demand served and annual net outcome under constructed holdouts.** "+
        link("q46/figures/robustness.svg","Figure 6"),
        "## Model Limitations",
        "- Physical results use discrete parameter settings and the existing Q1–Q4.1 models. The 0.25 s replay "
        "validates selected 0.5 s results; stochastic coverage does not certify a continuous optimum.",
        "- Tourist and rescue checkpoint fractions differ. Aligned gait is used for this optimization grid. "
        "Joint coverage and calibrated incident probabilities are unavailable, so public-operation safety remains pending.",
        "- Prices, demand, availability, charging and battery life are constructed. The fleet model uses a cycling "
        "provision and sequential finite-resource dispatch. Economic values are conditional scenario estimates.",
        "- The independent terrain and user tests are deterministic stress cases. Field workload, metabolic costs, "
        "joint loading, aging and real turnaround still require verification.",
    ]
    with output.open("x",encoding="utf-8") as f:
        f.write("\n\n".join(parts)+"\n")


if __name__=="__main__":
    render(*map(Path,sys.argv[1:3]))
