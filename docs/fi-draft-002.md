# FI-DRAFT-002 — previous-season player feature ablation

[Verified successful run](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49855345645), aggregate archive `data/fi_draft_research/features-run-49855345645-1.json`. Original source archive reused (FI-DRAFT-001 run 49807230055, Fantasy Football Calculator 12-team PPR mock-draft ADP); 11 source hashes verified. No new requests to the ADP provider. All forecast scoring uses previous season regular-season nflverse statistics, not current-year player performance. The synthetic timeline and train-only scaling checks passed, original 544-row market and blend MAE replicated exactly, and replacing each evaluation year's actual outcomes with 9999 left that year's predictions unchanged.

## Fixed research design

Position-specific ridge regression for market residual with fixed penalty 15, correction capped at +/-120 and point predictions floored at zero. Training only on earlier seasons, training-row market computed leave-one-row-out. Prior-year features: points, combined attempts/carries/targets, recorded weeks (not proven games played), opportunities per recorded week, TD and non-TD PPR points per opportunity (minimum 15 opportunities), late W13–18 vs early W1–12 opportunity and PPR change (>=2 recorded rows in each), late recorded-week fraction. Train-only imputation and scaling. No prior-history candidates fall back to market. Top/bottom ten selections made before outcome grading, unresolved outcomes reported separately. 2023–25 test seasons reused from previous phase; development evidence only, not independent holdout.

## Actual results

| Model | Recorded N | MAE | RMSE | Mean bias |
|---|---:|---:|---:|---:|
| ADP market | 544 | 58.60 | 72.29 | +0.94 |
| Fixed 75/25 blend | 544 | 57.91 | 72.58 | +3.95 |
| Learned history | 544 | 58.74 | 72.85 | +2.14 |
| + Volume | 544 | 59.23 | 74.04 | +1.66 |
| + Efficiency | 544 | 59.43 | 73.89 | +2.28 |
| + Momentum | 544 | 59.02 | 73.41 | +2.38 |
| All groups | 544 | 59.60 | 74.52 | +2.34 |

No new model improves over the fixed blend on aggregate MAE; even the blend has slightly worse RMSE than the market. Full model aggregate error is 2.92% higher than blend; also worse than market. For RB (181 rows), full model MAE 63.78 compared with blend 63.93 and market 64.98; marginal pooled improvement, not consistent across seasons (beats blend 2023 only). Other positions full model worse than both. No production or research champion change.

Top-ten target selection across three seasons: original blend 30 selected/29 resolved, 16 positive surplus, +11.26 mean realized points; learned history -3.32, volume -8.47, efficiency -12.07, momentum +2.97, all groups +9.99 (all 30 resolved, 17 positive). Target universe differs for each model's top ten; values descriptive, no independent superiority. All top/bottom and year/position metrics archived.

Coverage: 561 draft rows across 2023–25; 472 with prior statistics, 544 recorded season outcomes; 468 both. Efficiency has 468 complete feature rows; momentum has 428. Missing outcome not zero-imputed. Model uses historical revised data and mock-draft ADP; not ESPN/expert season projections, age, injury, rookie, coaching or team-change context. Combined late recorded fraction is not an injury proxy. Limited sample likely constrains learning; results do not prove these statistics lack predictive information.

## Decision and next research

Retain the simpler fixed blend as the current MAE research reference (market remains a comparator and lower RMSE). Do not promote FI-DRAFT-002. Expand historical date-qualified PPR ADP and prior player-stat training seasons, reserve a genuinely new evaluation season/predictive snapshot rather than tune on 2023–25. Build separate opportunity (role/workload) and efficiency models, with role-change and rookie pathways; test value-over-ADP independently of points error. No production/default branch change.
