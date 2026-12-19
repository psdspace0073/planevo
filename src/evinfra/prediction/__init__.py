"""Karnataka EV charging prediction and decision engine.

Stages (run in order by ``evinfra.prediction.pipeline``):

0. ``ingest``       data audit: schema, hashes, coverage, missingness, duplicates
1. ``supply``       evidence-graded unified charger supply layer (BEE + OCM + OSM)
2. ``forecast``     backtested BEV registration forecast (statewide, segment, district unit)
3. ``gaps``         MoP-norm corridor, urban-grid, settlement-access and resilience gaps
4. ``requirements`` charger requirements (norm and energy), region states, shortage dates
5. ``costing``      PM E-DRIVE category cost split (used by the planner)
6. ``planner``      budgeted maximal-coverage portfolio with baselines and sensitivity
7. ``backtest``     cluster-blocked spatial holdout with a pre-registered pass rule
8. ``national``     thin all-India state indicator table

Standard library only. Every output carries input SHA-256s and status tags
(observed, derived, modelled, assumption, scenario_unvalidated).
"""
