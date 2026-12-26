# FI-DRAFT-013 — Projected workload allocation
**Status:** exploratory, reused development seasons, no promotion.
**Reproduction:** [Actions run 51869409314](https://github.com/Lenardjr/NFL-Edge-/actions/runs/51869409314), artifact 17880753738 (fi-draft-allocation). CI succeeded; full summary matched local replay exactly. Inputs pinned to phases 1/expanded/role/availability/backfield; weekly files and dated depth snapshots verified against receipts.
[CI summary](../data/fi_draft_research/allocation-run-51869409314-1.json).

## Questions
Can a decomposed preseason RB workload projection improve accuracy or identify underpriced RBs? Can a dated backfield allocation supply plausible opportunity estimates when league-wide roster data is missing?

## Method
2018–19 seed fit; annual expanding fit and test 2020–25. 304 drafted RB-years with recorded prior-year history, 300 resolved; 168 ADP 25–124 slots, 166 resolved. Report missing outcomes rather than assuming zero. Prior 16-game season stats scaled to 17. Opportunities = passing attempts + rush attempts + targets. Market baseline is historical ADP-to-points mapping fitted only on earlier seasons, not ESPN's actual projections.
- Direct ridge versus factorized projections (recorded weeks × touches/targets per recorded week × points/opportunity). Snap factor replaces recorded weeks with offensive games × mean offensive snap share × opportunities per full-share game.
- Standardization and missingness indicators from training only; fixed ridge alpha 10, ranges clipped a priori; efficiency fitted on 15+ opportunity rows and weighted by capped opportunities. No target-season statistics as features. Target-column perturbation checks passed; pre-existing market and prior-team/trade feature provenance applies.
- Ranking: predicted surplus over market, then ascending ADP and ID. Market surplus is zero by definition, so its top five are earliest ADP in cohort. Event: normalized PPR ≥200 and surplus ≥50. Separate volume event ≥250 opportunities.

## Rolling results — discounted sample
| Model | Points MAE | Opportunities MAE | Breakout hits per resolved top 5/year | Mean actual surplus |
|---|---:|---:|---:|---:|
| history_factor | 58.61 | 70.72 | 7/30 (30 slots) | 17.32 |
| hybrid_direct | 57.24 | 68.46 | 9/30 (30 slots) | 28.08 |
| hybrid_factor | 56.90 | 68.12 | 8/30 (30 slots) | 33.03 |
| hybrid_room_factor | 57.13 | 68.94 | 8/30 (30 slots) | 25.95 |
| hybrid_snap_factor | 57.25 | 69.28 | 8/30 (30 slots) | 32.06 |
| market | 56.82 | — | 7/30 (30 slots) | -6.28 |
| market_factor | 58.34 | 69.56 | 6/29 (30 slots) | 23.61 |
| prior_season | 71.79 | 84.24 | 6/29 (30 slots) | 3.54 |

Direct hybrid 9/30 vs market 7/30, factor hybrid 8/30 with mean actual surplus +33.03. Market selected higher absolute-scoring players (182.74 mean PPR vs 169.48 direct hybrid), consistent with its early-ADP selection; not a cost-matched comparison. Across all 300 resolved RB-years market MAE 60.25 versus best factor hybrid 63.02. Snap factor on discounted rows estimates offensive participation within 2.81 games and snap share within 10.91 percentage points MAE (165 coverage-qualified rows). Predictive advantage not established.

## Separate dated snapshot pilot (2025 only)
Aug 24 07:14:21 UTC snapshot before Aug 25 cutoff; 32 teams and 225 RB/FB rows (including unidentified players). Allocate prior-year team opportunity budget shrunk 25% toward league median, reserve 10% for unlisted players; split remaining budget by blend of prior-three-year volume weights (1, .5, .25) and fixed depth rank weights exp(-.9*(rank-1)), FB .04. Efficiency is shrunk with 100 pseudo-opportunities at prior-year league efficiency. Every ledger balances; test-year history perturbation did not alter projections. 21/21 discounted names mapped, 20 resolved. History-heavy (25% rank mix) MAE 59.91, balanced (50%) 61.32, rank-heavy (75%) 63.30, market 61.48, historical-factor 52.15 on exact common names. Fixed assumptions not calibrated, one historical snapshot, no evidence for promotion.

## 2026 retrospective development case (selected after outcomes became known)
Aug 29 12:56:08 UTC snapshot before Aug 30 cutoff, 32 teams, 219 rows. Prior-year facts only; no 2026 outcomes or ADP numeric used. Both RB1. Approximate unrounded projections:
| Player | Scenario | Opportunities | PPR |
|---|---|---:|---:|
| Chuba Hubbard | history_heavy | 324.4 | 244.4 |
| Chuba Hubbard | balanced | 301.9 | 227.4 |
| Chuba Hubbard | rank_heavy | 279.3 | 210.4 |
| Chase Brown | history_heavy | 280.2 | 243.2 |
| Chase Brown | balanced | 267.1 | 231.8 |
| Chase Brown | rank_heavy | 254.0 | 220.4 |
Hubbard projects greater opportunities in all scenarios, but Brown leads in points under 2/3 due to higher modeled efficiency. Compare to actual acquisition cost later; not a demonstrated preseason call. Scenario spread is NOT a probability interval.

## Limitations and next gate
- Reused seasons, exploratory, no independent holdout. Fit all prior-history RBs from prior years only; report discounted and all prior-history separately. 2 discounted outcomes unresolved; no zero imputation.
- Recorded statistical weeks are not games healthy/active; snap model uses target training rows with corroborated coverage only, selection bias possible. No medical inference. Multiplying point components estimates a projection, not a calibrated distribution.
- 2018 seed prior-snap features sparse. Trade-only room contains no full free-agent roster; prior-team proxy may be wrong. No ADP team tags.
- Preseason depth pilot one year, fixed scenario assumptions and incomplete chart membership. Not trained on historical depth ordinal. Team budget conserved including 10% reserve. Scenario spread not a probability interval; rank/touch split assumptions not empirically calibrated.
- 2026 case selected retrospectively, uses prior weekly and timestamped Aug 29 chart only, never 2026 outcomes or numeric ADP. Not claimed historical prediction.
- Target season availability is not fully observed; statistical participation is not injury or medical inference.
- Rank, budget shrinkage and efficiency priors were chosen for transparency, not optimized or validated.
- No production change. Next: estimate uncertainty in relative workload/efficiency and draft value, use price/position-matched comparisons against the earlier-ADP benchmark; pre-register one prospective validation on unseen seasons and assess calibration and cost-adjusted decisions. Do not promote based on 2026 case or reused cohort.
