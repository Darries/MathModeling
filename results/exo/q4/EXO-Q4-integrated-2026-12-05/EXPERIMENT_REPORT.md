# Q4 Experiment Report

## Verification and scope

The clean run verified energy and time units, finite-grid nondominance, exact nested equality, lifecycle cost reconciliation, integer fleet constraints and pack restoration. [M0 replay](m0/benchmark.json) · [Verification record](validation.json)

## Joint Optimization Results

**Table 1. Representative battery and assistance configurations, 0.25 s replay.**

| Group | Role | Battery (kg) | Capacity (Wh) | Policy | Minimum savings (%) | Minimum ascent (m) | Certified |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tourist | light | 1.6875 | 303.75 | early | 0.9076 | 3,248.71 | False |
| Tourist | balanced | 1.8750 | 337.50 | early | 0.6786 | 3,568.09 | False |
| Tourist | endurance | 2.0000 | 360.00 | late | 0.5048 | 3,576.62 | False |
| Rescue | light | 1.0000 | 180.00 | early | 0.7117 | 1,065.09 | False |
| Rescue | balanced | 1.0000 | 180.00 | reference | 0.5858 | 1,064.44 | False |
| Rescue | endurance | 1.0000 | 180.00 | early | 0.7117 | 1,065.09 | False |

[Tourist replay table](q42/tourist/representative_designs.csv) · [Rescue replay table](q42/rescue/representative_designs.csv)

tourist: 5 nondominated configurations from 28 tested; rescue: 15 nondominated configurations from 28 tested. Seeded NSGA-II was compared with enumeration of the same finite domain. The third objective is a battery-use proxy. Synchronized joint evidence and a validated aggregate risk score remain unavailable. [Tourist seed results](q42/tourist/optimization_convergence.csv) · [Rescue seed results](q42/rescue/optimization_convergence.csv)

**Figure 1. Tourist conditional Pareto front and objective projections.** [Figure 1](q42/tourist/figures/pareto-diagnostic.svg)

## Comparison with Hierarchical Optimization

**Table 2. Utility under the common query budget and at search termination.**

| Group | Regime | Method | Utility J | Gap to finite-grid optimum |
| --- | --- | --- | --- | --- |
| tourist | equal_budget | S1 | 0.659309 | 0.003130 |
| tourist | equal_budget | S2 | 0.659309 | 0.003130 |
| tourist | equal_budget | S3 | 0.659309 | 0.003130 |
| tourist | equal_budget | S4 | 0.338090 | 0.324349 |
| tourist | equal_budget | J1 | 0.654967 | 0.007472 |
| tourist | full_search | S1 | 0.659309 | 0.003130 |
| tourist | full_search | S2 | 0.659309 | 0.003130 |
| tourist | full_search | S3 | 0.659309 | 0.003130 |
| tourist | full_search | S4 | 0.662439 | 0.000000 |
| tourist | full_search | J1 | 0.662439 | 0.000000 |
| rescue | equal_budget | S1 | 0.666667 | 0.000000 |
| rescue | equal_budget | S2 | 0.666667 | 0.000000 |
| rescue | equal_budget | S3 | 0.666667 | 0.000000 |
| rescue | equal_budget | S4 | 0.666667 | 0.000000 |
| rescue | equal_budget | J1 | 0.666667 | 0.000000 |
| rescue | full_search | S1 | 0.666667 | 0.000000 |
| rescue | full_search | S2 | 0.666667 | 0.000000 |
| rescue | full_search | S3 | 0.666667 | 0.000000 |
| rescue | full_search | S4 | 0.666667 | 0.000000 |
| rescue | full_search | J1 | 0.666667 | 0.000000 |

[Utility comparison table](q43/optimization_comparison.csv)

Exact nesting and joint search agree on a common feasible grid. Limited-query rankings are dependent on visit order. Measured times are cached-search times; equivalent M0 calls are reported separately. [Computational effort](q43/computational_cost.csv) · [Normalization](q43/normalization.json)

**Figure 2. Tourist utility surface and incumbent utility along the search paths.** [Figure 2](q43/figures/tourist-surface-and-search.svg)

## Life-Cycle Cost–Benefit Analysis

**Table 3. Annual costs and service benefits at reference utilization.**

| Design | Services/year | Cost (CNY/year) | Energy saved (kJ/service) | Net (CNY/year) |
| --- | --- | --- | --- | --- |
| tourist-1.6875-early | 180 | 4,316.30 | 176.52 | 2,883.70 |
| tourist-1.875-early | 180 | 4,340.81 | 166.03 | 2,859.19 |
| tourist-2-late | 180 | 4,356.86 | 149.87 | 2,843.14 |
| rescue-1-early | 540 | 5,774.74 | 59.82 | — |
| rescue-1-reference | 540 | 5,773.86 | 52.91 | — |

[Cost and benefit table](q44/cost_benefit_comparison.csv)

The lowest annual tourist cost at reference utilization is CNY 4,316.30 for tourist-1.6875-early. The ledger separates the initial battery from replacements. Cycling allocation is included once. Metabolic benefits are measured in energy units; rescue readiness does not earn rental revenue. [Lifecycle ledger](q44/life_cycle_costs.csv) · [Break-even table](q44/break_even_analysis.csv)

**Figure 3. Equivalent annual cost by component.** [Figure 3](q44/figures/lifecycle-cost-components.svg)

## Optimal Fleet Configuration

**Table 4. Reference profit, physical-benefit endpoint and certified admission.**

| Experiment | Solver status | Units | Services/year | Net (CNY/year) | Saved energy (MJ/year) |
| --- | --- | --- | --- | --- | --- |
| certified_admission | infeasible | — | — | — | — |
| reference_mix | optimal | 8 | 4,670 | 139,207.95 | 283.51 |
| epsilon_1 | optimal | 8 | 3,870 | 110,242.98 | 357.24 |

Acquisition and feasible daily schedules are integer-valued. Rescue resources are reserved. Certified admission is reported separately; an infeasible result has no allocated fleet. [Solver statuses](q45/experiment_status.csv) · [Fleet composition](q45/optimal_fleet_configuration.csv)

**Figure 4. Annual profit and physical-benefit trade-off.** [Figure 4](q45/figures/profit-physical-benefit.svg)

## Operational and Maintenance Strategies

**Table 5. Best annual-net plan in each tested charging mode.**

| Mode | Design | Tourist devices | Chargers | Spare packs | Services/year | Net (CNY/year) |
| --- | --- | --- | --- | --- | --- | --- |
| whole | tourist-1.6875-early | 8 | 4 | 0 | 4520 | 130,201.80 |
| swap | tourist-1.6875-early | 7 | 5 | 3 | 4920 | 147,071.33 |

[Charging-mode comparison table](q46/charging_vs_swapping.csv)

The swap-minus-whole difference in annual net outcome is CNY 16,869.53. Dispatch uses finite plugs and packs and restores pack readiness at the next day boundary. The safety policy uses a reference-trajectory energy estimate and generates warnings or staff interventions without automatic assistance changes. [Inventory checks](q46/battery_inventory_requirements.csv) · [Safety-policy outputs](q46/maintenance_policy.csv)

**Figure 5. Services and annual net outcome by charging mode.** [Figure 5](q46/figures/charge-vs-swap.svg)

## Sensitivity and Robustness Analysis

**Table 6. Best annual-net plan in each deterministic holdout.**

| Holdout | Design | Mode | Tasks completed | Physical violations | Demand served | Net (CNY/year) |
| --- | --- | --- | --- | --- | --- | --- |
| lighter_mixed | tourist-1.6875-early | swap | 6/6 | 0 | 90.77% | 147,229.03 |
| loaded_steeper | tourist-1.6875-early | swap | 4/6 | 2 | 76.57% | 120,316.14 |

[Holdout results table](q46/robustness_results.csv)

One-factor tests perturb the physical and economic inputs separately. Holdouts change terrain and user state together. Completion proportions describe these tested cases. [Physical sensitivity](q46/physical_sensitivity.csv) · [Economic sensitivity](q46/economic_sensitivity.csv)

**Figure 6. Demand served and annual net outcome under constructed holdouts.** [Figure 6](q46/figures/robustness.svg)

## Model Limitations

- Physical results use discrete parameter settings and the existing Q1–Q4.1 models. The 0.25 s replay validates selected 0.5 s results; stochastic coverage does not certify a continuous optimum.

- Tourist and rescue checkpoint fractions differ. Aligned gait is used for this optimization grid. Joint coverage and calibrated incident probabilities are unavailable, so public-operation safety remains pending.

- Prices, demand, availability, charging and battery life are constructed. The fleet model uses a cycling provision and sequential finite-resource dispatch. Economic values are conditional scenario estimates.

- The independent terrain and user tests are deterministic stress cases. Field workload, metabolic costs, joint loading, aging and real turnaround still require verification.
