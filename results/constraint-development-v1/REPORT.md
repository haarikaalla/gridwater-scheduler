# Combined-load development results

45 executed simulations. All results are exploratory; no final held-out experiment was run.

| Case | Stress | Method | Completed/offered | Energy kWh | Water L | Joint violation days |
|---|---|---|---:|---:|---:|---:|
| small-synthetic-20 | base | deterministic | 48/48 | 85.293 | 42.993 | 0.000 |
| small-synthetic-20 | base | variable-joint | 27/48 | 60.244 | 32.842 | 0.000 |
| small-synthetic-20 | base | constraint-joint | 39/48 | 73.386 | 38.419 | 0.000 |
| small-synthetic-21 | base | deterministic | 48/48 | 89.510 | 44.768 | 0.000 |
| small-synthetic-21 | base | variable-joint | 21/48 | 57.712 | 31.482 | 0.000 |
| small-synthetic-21 | base | constraint-joint | 18/48 | 54.229 | 29.994 | 0.000 |
| small-synthetic-22 | base | deterministic | 48/48 | 90.735 | 47.166 | 0.000 |
| small-synthetic-22 | base | variable-joint | 25/48 | 60.835 | 33.200 | 0.000 |
| small-synthetic-22 | base | constraint-joint | 25/48 | 60.851 | 32.868 | 0.000 |
| public-small | base | deterministic | 48/48 | 59.874 | 32.093 | 0.000 |
| public-small | base | variable-joint | 0/48 | 34.870 | 20.100 | 0.000 |
| public-small | base | constraint-joint | 48/48 | 59.874 | 32.093 | 0.000 |
| large-synthetic-30 | base | deterministic | 357/1000 | 268.110 | 163.260 | 0.000 |
| large-synthetic-30 | base | variable-joint | 68/1000 | 79.123 | 46.347 | 0.000 |
| large-synthetic-30 | base | constraint-joint | 91/1000 | 91.206 | 52.596 | 0.000 |
| large-synthetic-31 | base | deterministic | 355/1000 | 266.918 | 161.693 | 0.500 |
| large-synthetic-31 | base | variable-joint | 144/1000 | 120.876 | 70.797 | 0.000 |
| large-synthetic-31 | base | constraint-joint | 144/1000 | 123.164 | 72.103 | 0.000 |
| large-synthetic-32 | base | deterministic | 356/1000 | 268.082 | 163.462 | 0.500 |
| large-synthetic-32 | base | variable-joint | 81/1000 | 85.659 | 51.637 | 0.000 |
| large-synthetic-32 | base | constraint-joint | 82/1000 | 86.409 | 52.116 | 0.000 |
| large-synthetic-30 | heatwave | deterministic | 252/1000 | 220.828 | 157.274 | 0.500 |
| large-synthetic-30 | heatwave | variable-joint | 67/1000 | 88.340 | 60.798 | 0.000 |
| large-synthetic-30 | heatwave | constraint-joint | 89/1000 | 100.574 | 68.203 | 0.000 |
| large-synthetic-30 | demand-spike | deterministic | 350/1000 | 260.631 | 158.165 | 1.000 |
| large-synthetic-30 | demand-spike | variable-joint | 25/1000 | 53.247 | 31.071 | 0.000 |
| large-synthetic-30 | demand-spike | constraint-joint | 25/1000 | 54.087 | 31.864 | 0.000 |
| large-synthetic-30 | forecast-bias | deterministic | 357/1000 | 268.110 | 163.260 | 0.000 |
| large-synthetic-30 | forecast-bias | variable-joint | 243/1000 | 188.246 | 113.015 | 0.000 |
| large-synthetic-30 | forecast-bias | constraint-joint | 293/1000 | 218.527 | 131.276 | 0.000 |
| large-synthetic-30 | tight-water | deterministic | 137/1000 | 124.244 | 73.483 | 1.000 |
| large-synthetic-30 | tight-water | variable-joint | 68/1000 | 79.123 | 46.347 | 0.000 |
| large-synthetic-30 | tight-water | constraint-joint | 91/1000 | 91.206 | 52.596 | 0.000 |
| large-synthetic-30 | regional-outage | deterministic | 318/1000 | 238.752 | 146.196 | 0.250 |
| large-synthetic-30 | regional-outage | variable-joint | 43/1000 | 61.319 | 36.774 | 0.250 |
| large-synthetic-30 | regional-outage | constraint-joint | 66/1000 | 72.561 | 42.231 | 0.250 |
| public-window-0 | base | deterministic | 242/5774 | 114.285 | 56.148 | 0.000 |
| public-window-0 | base | variable-joint | 4/5774 | 12.675 | 6.170 | 0.000 |
| public-window-0 | base | constraint-joint | 199/5774 | 98.536 | 47.621 | 0.000 |
| public-window-1 | base | deterministic | 222/4762 | 96.444 | 52.780 | 0.000 |
| public-window-1 | base | variable-joint | 8/4762 | 14.406 | 7.784 | 0.000 |
| public-window-1 | base | constraint-joint | 212/4762 | 92.786 | 50.552 | 0.000 |
| public-window-2 | base | deterministic | 265/7049 | 113.068 | 59.098 | 0.000 |
| public-window-2 | base | variable-joint | 9/7049 | 14.674 | 7.564 | 0.000 |
| public-window-2 | base | constraint-joint | 244/7049 | 105.432 | 54.528 | 0.000 |

The method is experimental and is not promoted. See matched_service.csv before comparing savings. Equal task counts alone do not match service. Binomial intervals in the table assume independent days; real serial dependence invalidates that interpretation. One to four observed days cannot certify a 5% risk target.

Regional bidders are deterministic controllers, not LLM agents. The new implementation bounds candidate memory by one job; hourly history and output records still grow with experiment length. Environmental limits and deadlines are unchanged. Combined-load endpoint calibration is an application of existing conformal robust optimization ideas; novelty is not established.

Public windows include every eligible successful short single-instance task in each specified arrival window, not every trace record or complete multi-task jobs. Site resources are intentionally kept equal and fixed across schedulers; overload is reported, not removed. Environmental windows are development windows from one season range, not three independent seasons.

Remaining gates: broader matched-service evidence, exact published-method reproduction, full closest-paper review, independent seasons and realistic workload/resource scales, justified facility budgets and cooling models, frozen final protocol, controlled ablation/scalability and optional hardware measurement.
