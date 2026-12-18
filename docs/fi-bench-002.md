# FI-BENCH-002 — Competitive benchmark and market-discovery comparison

Research only. No recommendation, production promotion, league transaction, or superiority claim.

## Frozen inputs and evaluation protocol

- FI weekly projection archive: data/fi_forward_archive/run-49717840349-1.json (Dec 15 11:23 PM EST).
- ESPN-derived weekly projections: data/fi_benchmark_archive/run-49718876302-1.json (Dec 15 11:31 PM EST; 7.55 minutes later).
- Waiver/market freeze: data/fi_waiver_forward/run-49905684999-1.json (Dec 16 4:10 PM EST).
- All three verified by exact SHA-256 in research/fi_competitive_benchmark.py; FI player/game keys, forecasts and timestamps cross-checked; no recalculated FI projections or waiver opportunity/recent lists.
- Additional benchmark protocol established Dec 18 after first Week 15 kickoff, without consulting any target outcomes. Frozen source forecasts truly predate kickoff; the additional protocol is not a preregistered Week 15 performance experiment. Lock this protocol before the next fresh cohort.
- ESPN comparator is raw projected stats rescored to fixed PPR, not verified ESPN UI score. Anonymous undocumented provider API; missing projections excluded. Ownership is global provider field; not verified individual league availability.
- Primary weekly grading uses common-component actual PPR, same resolved observations for all strategies. The original FI-BENCH-001 code used baseline-close pairs despite its documentation saying ESPN-close; this new report explicitly separates both filters. Close means at most 5 points on the specified forecast, 3-point disagreement is a descriptive threshold. Pairs overlap; not independent games or wins.

## Outcome-free comparison

172/199 matched (86.43%). Average absolute projection disagreement 2.005 points. FI higher by >=3 points for 1 player, ESPN higher by >=3 points for 39.

| Position | Matched | Mean absolute disagreement | ESPN-close pairs | Strict FI/ESPN order reversals |
|---|---:|---:|---:|---:|
| QB | 25 | 3.311 | 233 | 83 |
| RB | 44 | 2.505 | 457 | 123 |
| WR | 65 | 1.790 | 1239 | 250 |
| TE | 38 | 0.935 | 518 | 82 |
| FLEX (includes same-position pairs) | 147 | 1.783 | 5629 | 1273 |

Disagreement is not predictive accuracy; the one cohort cannot establish statistical significance. Test both score error (MAE/RMSE/bias) and close-pair regret on the same recorded observations. Strict reversal count excludes ties.

## Waiver market comparator

194 candidates, all four ranking inputs present, RB 47/WR 85/TE 62, <=30% global ownership. Same pregame candidate screen, top 3 per position, stable player-ID tiebreak; FI opportunity and recent-point lists reproduced exactly from frozen rankings. Additional baselines rank highest ownership and highest provider-reported ownership change (its time interval is not independently verified). No new player screening after kickoff. Opportunity shares 5 of 9 with recent points, 2 of 9 with ownership, 3 of 9 with change. Four opportunity selections appear in neither market shortlist:

| Player | Position | Ownership % | Provider change |
|---|---|---:|---:|
| Jaylen Wright | RB | 24.09 | -3.62 |
| Mack Hollins | WR | 14.07 | -0.86 |
| Chris Bell | WR | 1.02 | +0.02 |
| Xavier Restrepo | WR | 1.04 | -0.49 |

These are archived alerts, not current pickups. Distinct from market lists does not mean ahead of the market. Compare documented two-of-three starter weeks (RB/WR >=12 PPR, TE >=10), unresolved possible hits and recorded points after full weeks 15–17. Unrecorded outcomes not failures; sum of recorded points is incomplete when weeks missing. No actual ownership lead-time or future ownership rise inferred.

## Validation and current status

Local tests: exact hash and selection verification, premature week/horizon gates, synthetic perfect-prediction grading, missing-score handling, synthetic 2-of-3 breakout and all-unresolved fixtures passed. Real run https://github.com/Lenardjr/NFL-Edge-/actions/runs/50306764486 appended data/fi_competitive_benchmark/run-50306764486-1.json. At Dec 18 8:38 AM EST the evaluation determined PENDING_FULL_WEEK and PENDING_FULL_HORIZON (0 of 3 completed weeks); no player outcome file requested, 0 grades computed. Full grade requires schedule scores, 24h after last kickoff, matched recorded outcomes. No partial week scores used. Workflow can be rerun with workflow_dispatch on research branch after completion; no recurring schedule enabled, no original archive overwritten.

## Next step

Freeze fresh Week 16 weekly FI and ESPN projections together before kickoff, with coverage and immutable hashes, and identical prospective protocol; freeze market fields before each subsequent target week. Obtain repeated evaluations across weeks/seasons, test actual incremental ownership change across comparable provider snapshots and user-reported availability, and do not tune model weights to the same holdout results. Assess performance and uncertainty before production promotion. 
