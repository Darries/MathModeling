# Q4 figures and data

The PDFs are under [figures/q4](../figures/q4/). **I** denotes results/exo/q4/EXO-Q4-integrated-2026-12-05. Plotting scripts are in code/exo/q4. The manuscript includes the grid search paths, fleet trade-off and dispatch-mode comparison. Six supporting PDFs are available for review and reproduction.

| PDF | Data and renderer | Caption and interpretation |
|---|---|---|
| joint-vs-hierarchical-paths.pdf | **I**/q43 utility_surface, search_path and optimization_comparison CSVs; plot_grid_search_paths.py | Tourist full-search incumbent paths for S1–S3 and J1. Squares denote the common blockwise optimum and the star denotes the finite-grid maximum. |
| dispatch-mode-comparison.pdf | results/exo/q4/EXO-Q4-review-sensitivity-2026-12-06/dispatch_sensitivity.csv; plot_dispatch_comparison.py | Reference-rule annual services by mode and the net-benefit gain from swapping across seven dispatch rules. |
| tourist-surface-and-search.pdf | **I**/q43 utility_surface, search_path, optimization_comparison and computational_cost CSVs; plot_solver_comparison.py | Tourist utility at tested settings, returned utility and incumbent paths. Crosses mark excluded settings. The dotted reference is the finite-grid maximum. Shading starts at the ten-query cap. Grid cells are categorical and curves are recorded step paths. |
| tourist-pareto-diagnostic.pdf | **I**/q42/tourist joint_search_results and pareto_front CSVs; plot_joint_optimization.py | Tourist conditional Pareto projections of first-limit ascent, checkpoint savings and battery-use fraction. The count panel covers the seven tested battery settings. |
| lifecycle-cost-components.pdf | **I**/q44/life_cycle_costs.csv; plot_lifecycle_economics.py | Equivalent annual costs in CNY/device at 75% utilization in the constructed reference scenario. Stack totals include annual battery replacement once. |
| profit-physical-benefit.pdf | **I**/q45/deployment_tradeoff.csv; plot_delivery_figures.py | Annual net fleet benefit in thousand CNY versus metabolic energy savings in MJ. Five epsilon settings yield three distinct points. The side panel retains the tested settings and services for each outcome. |
| charge-vs-swap.pdf | **I**/q46/charging_vs_swapping.csv; plot_operations.py | Annual tourist service volume and net benefit by mode under a constructed budget and demand scenario. The resource grid includes finite plug and battery counts. |
| robustness.pdf | **I**/q46/robustness_results.csv; plot_operations.py | Demand served and paired annual net benefit by design in two simulated holdouts. Task counts cover the six tested route prefixes. Segments pair charging modes for the same design. |
| trace-balanced.pdf | **I**/q42/tourist/trace-balanced.csv; plot_joint_optimization.py | Refined 0.25 s T0 and T4 endurance histories for the 1.875 kg early policy. Fatigue, battery energy in Wh and assistance in W are plotted against time. This figure is copied directly from **I**. |

Rendering commands: [Q4 reproduction guide](https://github.com/Darries/MathModeling/blob/adb5b92bbb52d836d23fc55e0a995ac04f5f427e/code/exo/q4/REPRODUCE.md). The plotted results are deterministic simulations.
