# FI-EDGE-008 — Opportunity path and confidence-aware draft decisions

## Fixed chronological test
ADP archives and previously verified player forecasts 2018–25. Use rolling train years strictly preceding each evaluation year (2022–25); same-position adjacent prices, at most 12 ADP picks apart, ADP <=160, disjoint by position-season, offset zero primary. Test offset one and 24-pick maximum as sensitivities. These are decision analogs not actual co-availability or actual roster results. Archived market/combined/blend projections already precede their target year. Verify role predictions, master, weekly input digests. Age at Aug 1; prior experience and rookie draft capital only when known by year. Prior-year role features: QB attempts+carries, skill .65 carries+1.5 targets, within-team same-position opportunity share and strongest peer gap, last four recorded games on player's final prior-season team, share change against earlier on that same team, volume floor, non-TD efficiency, TD fraction. Dated trade/draft context from verified role archive. No contemporary chart or health inference. Unknown history flagged, not assigned zero production. Results graded on archived normalized season PPR; extra outcome is documented starter-threshold games weeks 1–17 (QB18/RB12/WR12/TE10), not actual selected starters.

Compare earlier ADP control, existing combined projection override, direct position-specific pair logistic and ridge using market+rolling forecasts, then role and opportunity-path add-ons. Fixed before grading: unconditional override if raw pair model probability >=.5; selective gate probability >=.65 AND projected season points gain >=15. Imputation/scaling train-only. Current-year outcomes mutated to verify features unchanged. Missing outcomes remain unresolved. Reused development seasons, not an independent holdout.

## Results: primary 303 attempted, 284 resolved
| Policy | Overrides | Correct overrides | Mean season PPR gain per resolved decision | Documented starter-level game count change |
|---|---:|---:|---:|---:|
| Follow ADP | 0 | 0 | 0 | 0 |
| Existing combined projection | 107 | 56 | +2.25 | -31 |
| Direct pair, market + previous forecasts | 153 | 83 | +7.28 | +26 |
| Direct pair + role | 135 | 71 | +4.29 | +14 |
| Direct pair + role + historical opportunity path | 128 | 66 | +3.49 | -4 |
| Selective base gate | 8 | 4 | -0.26 | -4 |
| Selective role gate | 53 | 24 | -1.87 | -52 |
| Selective opportunity gate | 57 | 26 | -1.09 | -44 |

The primary direct-pair improvement is not robust: alternative 12-pick offset: base -1.92 points, wider 24-pick +4.77. Existing combined: +2.47 / +2.87. Ungated role +2.08/+3.26, path +2.29/+2.93. Selective path +0.62/-0.32. 2025 path gate 7/10 wins, +2.91 per resolved decision, but 2022–24 19/47 and -2.58. No production promotion. Raw probability poorly calibrated; e.g. primary path predictions .65–.8 average .725, actual win rate 23/54 (42.6%); .8–1.0 average .870, actual 8/14 (57.1%). The uncalibrated gate is NOT an actual 65% chance. Posthoc missing-history audit: 37 both-history high-confidence overrides, only 16 wins and -444.16 points; missing history is not the sole problem.

## Hubbard counterexample and another decision
2024 Chuba Hubbard (ADP 108.8, 241.6 PPR) vs Blake Corum (110.3, 33.5). Opportunity-path gate wrongly preferred Corum (raw probability .683, projected gain +21.69; realized -208.10). Corum was a rookie without prior NFL history; the model lacked a verified current backfield workload/availability allocation and its raw confidence was misleading. This is a retrospective model miss, not a causal diagnosis of which individual feature caused it. 2025 Alvin Kamara vs James Cook (29.7 vs 33.7 ADP): same gate correctly chose Cook, +201.50 realized points. Both cases from primary evaluation, not independent tests.

## Product decision
Maintain ADP/league-replacement baseline; do not deploy direct pair scores or a general 65% override gate. Preserve auditable role, prior participation, age, efficiency and ceiling as scouting features. Next priority: separate paths for established NFL veterans and players without NFL history, acquire trustworthy preseason dated role/team/depth evidence (rather than provider's mutable team labels), and test opportunity-adjusted points with a distinctly defined availability component. In-season: examine add-vs-drop expected starter games and QB insurance under league-specific replacement availability, independent of raw historic ceiling. Need a fresh prospective holdout before claiming commercial edge. Site unchanged.
