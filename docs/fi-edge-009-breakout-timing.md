# FI-EDGE-009 — Breakout timing: next-season readiness

## Design (primary broad cohort)
All skill positions, historical NFL player-week files through W16 of each feature year (2018–2026); late window W11–16 vs earlier W1–10. Eligibility: >=6 recorded games, >=3 early and >=3 late, fewer than six documented starter-level games (QB18/RB12/WR12/TE10 default PPR); stable position within year. All players are NFL observation candidates, not demonstrably free or cheap. Outcome: at least six documented starter-threshold games through W16 of the following year, independently three by W8 as an early-readiness outcome. Missing scoring records and nonexistent next-year records are explicitly counted, not fabricated as actual zero points. Target is documented production, not full health-adjusted potential or draft return. 2026 outcomes use existing pinned Scare archive through completed W16, independent of W17. Forecasting cutoff matches W16 throughout, not a full completed-season pre-draft forecast.

Compare simple ranking by late-week PPG, rolling logistic using points, record counts, age, experience, position, then role (weighted carries/targets or QB attempts+carries, late team-position share, same-team change, strongest-peer gap, workload floor), then efficiency (non-TD production per opportunity, TD fraction). Train only on completed prior target-year W16 observations as of each feature cutoff; 2019–21 initial training, target years 2022–26. Median imputation/scale train-only, fixed C=.25. Same capacity top five per position/year. Invariance test: appended future-week records don't change cutoff features, mutation of target outcomes doesn't change predictions. Historical master and weekly digests verified; current 2026 projection pinned separately. No new information sourced after the capture.

**Broad cohort outcomes**: 1,212 candidates 2022–26, 105 documented hits, 168 candidates with no known target-year score. Prior results reused. 2026 was examined after the Corum example, NOT independent validation.

| Policy | 2022–25 hits / 80 | 2026 hits / 20 | Total /100 |
|---|---:|---:|---:|
| Late PPG | 21 | 8 | 29 |
| Points model | 24 | 6 | 30 |
| Role model | 30 | 3 | 33 |
| Full efficiency model | 32 | 3 | 35 |

Probability Brier role/full vs points slightly better 2022–25, worse 2026; no reliable uplift across years.

## Follow-up developmental stratum
Broad initial cohort includes established players who had down years. After broad run, separate:
- Development: known 0–2 NFL years of experience as of cutoff, archive covers rookie year, no observed earlier season with >=6 starter weeks through W16.
- Rebound: observed previous qualifying season.
- Unclassified/other veteran: remaining, no inference of absence of career production.

Refit development-only models using identical frozen settings, outcome and capacity. Posthoc subgroup NOT an independent confirmation. 519 development candidates in evaluation, 47 hits, 98 provisional 2027 candidates. Historical shortlist 5 per position/year; only two 2027 QBs eligible, so provisional list has 17 slots per model.

| Policy | 2022–25 hits /80 | 2026 hits /20 | Total /100 | Mean documented starts/pick |
|---|---:|---:|---:|---:|
| Late PPG | 15 | 6 | 21 | 3.22 |
| Points | 19 | 4 | 23 | 3.38 |
| Role | 22 | 3 | 25 | 3.52 |
| Full | 22 | 3 | 25 | 3.52 |

Role Brier .0675 vs points .0708 in 2022–25; .1018 vs .0910 in 2026. No production model promotion. Late PPG remains a strong simple early screen. The relative benefit is not stable; no new model weights based on 2026.

## Timing evidence
2025 Corum was #3 of 35 eligible developmental RBs by late W11–16 PPG (11.72), #5 by points model, #8 by role and full. Actual 2026 recorded ten starter weeks through W16. Late PPG and points shortlist identified him; richer models missed. 2024 cutoff did not produce next-year success (2025 four starter weeks) but second-year success. In broad 2022–25 cohort, 35 player-year cases failed the first-year documented six-start outcome then succeeded the second year. Separate horizons; no retiming first-year misses as first-year successes.

## Candidate screen for 2027 (as captured January 1, 2027)
This is a *research watchlist*, not draft rankings. 98 developing candidates. All 4 methods select Omarion Hampton, Emmett Johnson, Kyle Monangai, Dylan Sampson (RB), Antonio Williams and Ted Hurst III (WR), Eli Raridon and Mason Taylor (TE). Shedeur Sanders and J.J. McCarthy are the only eligible QB candidates, so their appearance is not strong discrimination. 2026 team is historical, not guaranteed 2027 team. Model disagreement: highest late-PPG developmental WR Reggie Virgil was selected by simple late PPG alone; track as a watch candidate, do not claim breakout probability. Role growth notably positive for Williams, Hurst, Hampton and Sampson; Monangai and Taylor have negative recorded workload changes despite shortlist agreement. No current draft ADP, verified post-season depth chart, health or 2027 roster information. Full shortlist in compact receipt; 2027 target is ungraded, update after W18 and offseason changes.

## Next
Freeze baseline late-PPG and limited role watchlists; record actual preseason price/roster/depth snapshots before 2027 drafts. Check 2027 outcomes prospectively and compare to market at acquisition date. During season, test the same timing distinction at actual weekly cutoffs over three/five-week horizons, with role trajectory, competition, cost of dropping a player, and real ownership when authorized. Do not deploy general draft or waiver boosts from these mixed historical tests.
