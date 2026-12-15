# Research and implementation decisions

## 15 December 2026

1. User approved A first, with B/C additions selected for effectiveness, and provided the private `haarikaalla/gridwater-scheduler` repository. Implement an inspectable initial project there.
2. Use SciPy/HiGHS MILP and CPU-friendly seasonal forecasting. No commercial solver, paid API or GPU requirement.
3. Keep explicit energy and water objectives. Carbon and cost are optional weighted terms with stated coefficient provenance.
4. Use simultaneous environmental-path calibration as an existing method. Do not claim it or union-bound reasoning as an invention.
5. Add cache and regional bidders as ordinary software modules. Do not add LLM or reinforcement-learning agents solely for complexity.
6. Add rolling replanning, optional power scenarios and regional caps. Defer active migration, failure recovery and learned controllers until data and benefit justify them.
7. Separate synthetic fixtures from public trace replay. The latter retains all assumptions and known-service-time limitations.
8. Public EIA file and Alibaba checksum were validated. NOAA's former direct CSV route now returns an HTML explorer; switch to the officially documented NODD bucket and reject HTML in the downloader.
9. An initial pilot discovered a NumPy boolean serialization bug in violated-day outputs. Fix and add a regression test; retain initial failed-run records in the development log.
10. Do not promote lower energy totals when stricter schedulers complete less work. Report admission and negative results prominently.
11. A full publication study and journal ranking assessment remain separate from executable software completion. No manuscript is authorized or created.
