# Q4 mathematical and experimental supplements

## Capacity and comparison

For each integration interval of duration Δt seconds, the model accumulates electrical use P_e Δt/3600 Wh and metabolic use P_met Δt J. The Q4 wrapper reconciles these integrals with the upstream cumulative states. At 1 and 4 kg the nominal capacities are 180 and 720 Wh. Formation of the reserve constraint uses the actual arrival state before the Q3 restart. The simulator ends a fixed-route trial at its target or the first physical limit. Endurance trials continue along the repeated route to the first physical limit or time horizon. Time-horizon and numerical failures are excluded from the Q4.2 candidate grid.

At the target the unequipped reference uses the same terrain, person and integration step. The energy-saving percentage divides the paired metabolic difference by the unequipped metabolic integral. The checkpoints are different across the two user groups, and their modeled savings are interpreted within each group. Policy switching is an empirical power adjustment. It neither estimates delivered per-joint torque nor modifies the inherited state equations.

## Annualized device cost

With battery price b in CNY/Wh, pack capital cost is b times nominal Wh. Replacement instants t are positive multiples of the cycle life divided by annual equivalent cycles. The equivalent annual capital charge is the sum of body, infrastructure, initial pack and discounted replacements divided by the annuity factor. If yearly use is zero, the replacement interval is unbounded and there are no scheduled replacements. A replacement at retirement is excluded.

For each route the reference whole-device cycle includes travel, handling and charged battery energy divided by charging efficiency and plug power. The capacity uses the longest modeled complete cycle: annual open days times the integer quotient of open hours by that cycle. The target utilization multiplies capacity before flooring to an integer service count. Rental income counts tourist services only; the annual ledger includes electricity, cleaning, staff and maintenance. Break-even price is annual cost divided by service count when that count is positive. The first break-even volume is checked over the feasible integer range because replacement events can change the ledger discontinuously.

## Fleet objective and service feasibility

For device d, route j, and season s, define route contribution g_dj as rental less cleaning and grid electricity. Let A_s be the number of days in season s, c_d the initial procurement cost and a_d the annualized fixed charge. A feasible integer pattern π satisfies the day-length bound on summed route cycle times and admits only enabled routes. The incremental wear charge w_d is continuous and nonnegative. Its lower bound is modeled seasonal energy wear minus the annual allocation credit on the initial fleet packs. This is a provision distinct from the dated replacement ledger.

The MILP maximizes the sum of A_s times route contributions over daily patterns, minus the purchase-count-weighted fixed charges and residual wear. Annual physical benefit in MJ is the sum of A_s times modeled savings in kJ per comparable service divided by 1000. The same integer model can enforce an ε lower bound on that benefit. The reference budget is 65,000 CNY, with route demand caps, a 25% floor within each season and one dedicated compatible rescue unit. Multiplying per-day schedules by season lengths gives annual service counts. The representative solve uses 240 open days. An empty procurement vector cannot meet the positive rescue reserve or service floor.

## Additional validation and scenario contrasts

- The source validation recorded four baseline cases, 40 weight comparisons, 60 economic cases, 32 MILP cases and 18 inventory checks. The Q4 manuscript audit independently recomputed finite nondominance, normalized utilities, nesting differences, annual cost aggregation, and the operating net benefit difference.
- The tourist conditionally eligible normalized grid uses height bounds 3243.96–3576.62 m, saving bounds 0.44710–0.90766% and battery-use bounds 0.75297–0.88767. Rescue uses respective bounds 975.44–1065.09 m, −0.24224–0.71169% and 0.23327–0.43703. The ranges are for the frozen 0.5 s grid.
- Changing battery energy density alone from the baseline 180 to 165 or 195 Wh/kg changed tourist T4 arrival energy from 58.40 Wh to 38.37 or 83.05 Wh in the configured sensitivity trial. This is an arrival-state comparison; nominal capacities also differ.
- The safety classifier uses intervention for a negative energy margin, fatigue reaching 1, or a failed joint check. For other cases, energy margin below the reserve, fatigue reaching 0.999, or joint status other than pass triggers a warning. The modeled dispatch recommendations are staff holds or recoveries, without automatic controller changes. Risk scores have no assigned incident probability.
