# FI-REGISTRY-001 — Consolidated evidence register

Research-only edition. 10 capabilities, 18 pinned archive/document files verified by exact SHA-256, 0 production-eligible capabilities. No pooled model accuracy: draft-season points, waiver selection rates, roster three-week score deltas and weekly forecast MAE have different denominators and objectives. Historic research cohorts overlap and include development-season reuse; no aggregation of apparent wins. Source documentation (rather than primary row-level archive) used for earlier weekly forecast, lineup and availability audit, explicitly labeled. This edition does not automatically consume future results; later prospective archives are flagged for review.

| Capability | Evidence | Research decision |
|---|---|---|
| Preseason valuation | Retrospective 544 recorded recent player-seasons: market MAE 57.94, blend 57.71, history ridge 57.46, all features 58.30 | Simple comparators; no complex model promotion |
| Draft construction | 673/960 common synthetic room cases: 8-team market scarcity +31.36 season lineup pts vs ADP; 12-team starter scarcity +20.06 vs ADP | Format dependent; 12-team direct gain sensitive to 2019, no independent holdout |
| Weekly points | Documented 2,407 historical player-weeks, baseline 6.899 to role-adjusted 6.157 MAE including missing-score proxy, recorded only 5.900 to 5.684 | Retain locked comparison, don't conflate missing-score proxy with DNP |
| Start/sit | Documented 2,981 synthetic matchups, component mean +4 net wins vs baseline | No established decision advantage, keep comparator |
| Availability | 409 absent score records, 32 with actual recorded offensive snaps | No inference of inactive from missing record; official inactive source unvalidated |
| Waiver breakout | 184/765 vs 150/765 opportunity vs recent points, +4.44pp; with cooldown 156/765 vs 146/765, +1.31pp; known late 71/562 vs 70/560 | Retain opportunity candidate with honest attenuation; no demonstrated actual free-agency or lead-time edge |
| Acquisition | 376/680 common normal; 8-team roster-value +6.87 vs hold and opportunity +6.04, 12-team opportunity +6.37 vs roster-value +3.67 | Format dependent; depth stress separate and synthetic |
| Trade | 566/680 common normal; roster-value +1.69/+0.93 vs hold (8/12); retention veto avoided 28 losses but forfeited 57 profitable moves | Retain roster-value and warn on sensitivity; no actual acceptance evidence |
| Market anticipation | 194/194 interim low-owned matches after 41.9h; opportunity -0.10pp, momentum +0.78pp; no 5pp hits or production grade | Observational only, primary checkpoints pending |
| ESPN comparison | 172 matched Week 15, 0 actuals graded; Week 16 readiness pending | No superiority claim, preserve pregame archives |

The release gates require independent target outcomes against appropriate baselines, actual league context when relevant, reliable source timing/scoring/participation and explicit review. No automated roster, waiver, draft or trade action. All results are descriptive, not real fantasy league wins or guarantees. Draft season score and three-week roster score not additive.

Tests: exact 18 source hashes; matching cohort checks; correct resolved vs attempted denominators; altered archive, missing selector and production-promotion flag rejected; synthetic new future artifact surfaced but no status promotion. GitHub run https://github.com/Lenardjr/NFL-Edge-/actions/runs/50327508755 passed and appended data/fi_evidence_registry/run-50327508755-1.json. No new prospective artifacts relative to pinned edition at run. Source 34fd917b82a8637582241ca443559992db73afb3; workflow 6d3e5c0b3d39009301625c169ce4e68e08fc9935. The generated JSON is the authoritative version of the registry. No production/default branch change.

## Next
1. Execute eligible locked prospective evaluations and market checkpoints; update registry in reviewed new edition rather than revise old results.
2. Standardize actual league scoring/roster settings and read-only intake, especially 8-team combined receiver format; actual roster not provided.
3. Design sequential season-long replay linking draft, roster, weekly lineup, acquisition and trade policies without resetting league each week, no hindsight or retroactive availability. Reserve independent seasons/forward evidence and assess incomplete outcomes and transaction constraints.
4. Validate timestamped inactive/availability sources.
