# WaterWise comparator: explicit approximation

Primary paper: [Jiang et al., PPoPP 2025](https://doi.org/10.1145/3710848.3710891), [full text](https://arxiv.org/html/2501.17944v2), [authors' implementation](https://github.com/LukeJYK/PPoPP25_WaterWise).

`Policy(objective='waterwise-strict-approx', risk='point')` implements equal-weight per-job normalization of operational carbon and scarcity-weighted water (Eq. 7; operational part of Eq. 6). The objective is integrated into GridWater's existing MILP, capacity checks and deadline rules. It is **not a reproduction of WaterWise** and cannot substantiate a claim of outperforming that system.

| Element | This comparator | Difference from paper |
|---|---|---|
| Carbon/water objective | 0.5 carbon/max + 0.5 weighted water/max | Operational components only; no embodied inventory |
| Water weighting | Total operational water × (1 + site score) | Same form, but site scores are scenario proxies; indirect generation watershed is unknown |
| Normalization | Maximum over this job's region/time/mode candidates | Paper's region-based normalization |
| History learner | Omitted | Paper Eq. 8 includes historical regional penalties |
| Delay | Hard per-job deadlines | Paper permits penalized delay relaxation under infeasibility; user explicitly prohibits this |
| Capacity | GPU and memory reservations | Paper evaluates CPU-node clusters |
| Forecasts | Same seasonal forecasts as other GridWater methods | Paper's controller uses current estimates/history |
| Queue control | Rolling horizon, lexicographic admission priority | Different from published slack manager |
| Runtime/power | Same known runtime assumption and input coefficients as other methods | Not WaterWise's measured AWS CPU workload profiles |

Unknown carbon/embodied factors are not invented. The approximation is clearly named in outputs. A paper-grade comparison still needs the authors' native artifact on a compatible workload and a separately reported strict-deadline adaptation.
