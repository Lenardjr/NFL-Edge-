# FI-EDGE-007 — Does repeatable upside improve acquisition decisions?

## Fixed test
Keep FI-SCARE-001 classification separate from player value. Add its historical index, major-game rate, repeat flag, played exposure and unknown-scoring count to two existing models, not to the production site. Position thresholds, recency weights and six-game smoothing are inherited; the positional smoothing prior uses only seasons preceding each feature year to avoid look-ahead into training rows. Draft repeatability uses the preceding completed season; weekly uses the current season up to the previous week. Archive begins in 2018. No 2026 results in fitting or evaluation. 2019 onward training, expanding prior-season fit, 2022–25 evaluations. Reused historical years, no untouched holdout. As-of historical reconstruction, not a claim of actual historical publication.

Draft: 563 late-price candidates, 542 have legacy recorded outcomes; the previous role + prior spike model serves as primary control. The existing value event is starter-tier finish (QB/TE top 6, RB/WR top 12) and at least 3/6 positions of surplus, starting outside that tier. Compare top choice inside position and 24-pick overall ADP buckets (primary) and 12-pick buckets (sensitivity); actual choices in the same band are not guaranteed to coexist at a real snake-draft pick. Use resolved paired outcome coverage, and separate common coverage across all four policies. PPR regular-season weeks 1–17, not custom league rules. These are individual player decisions, not team win or starting-lineup points.

Waiver: 5,996 RB/WR/TE pre-breakout decision observations (weeks 5–12, modest recent scoring, >=2 recent records), 441 documented successes. Same role model with and without scare features; market/recent comparator. Same shortlist capacity: 3 per position per week, three-week player cooldown; realized 288 alerts per policy. Success = at least 2 documented starter-level games of following 3 (12+ RB/WR, 10+ TE). Unknown outcomes remain explicitly unresolved and not documented successes, no zero imputation. This is a candidate-pool alert comparison, not measured waiver availability, ownership, acquisition, or roster utility. QB not included because original emerging panel does not cover QB.

## Draft results
| Matched comparison to existing role+spike | Resolved pairs | Draft-value hits base / scare | Mean PPR difference |
|---|---:|---:|---:|
| 24-pick, 2022–24 | 58 | 7 / 10 | +5.72 |
| 24-pick, 2025 | 22 | 3 / 3 | -5.00 |
| 24-pick, all | 80 | 10 / 13 | +2.77 |
| 12-pick, 2022–24 | 91 | 11 / 10 | +0.33 |
| 12-pick, 2025 | 31 | 5 / 5 | -5.62 |
| 12-pick, all | 122 | 16 / 15 | -1.18 |

Common resolved 79 broad-band picks: highest ADP 10 hits / 152.94 PPR, market logistic 8 / 151.93, role+spike 10 / 154.87, challenger 13 / 157.67. Across 120 narrow-band picks highest ADP 9 / 146.28, market 9 / 144.99, role+spike 15 / 147.51, challenger 14 / 146.31. The 2025 and narrow-band results do not support adding a general scare boost; probabilistic Brier scores were worse than role+spike in both time periods. No cherry-picking price band.

Illustrative changed decisions, post-run not independent: 2023 QB Brock Purdy (ADP 152.5, 295.6 PPR) instead of Kenny Pickett (152.3, 110.2) improved +185.4. In the 2022 narrower band, Elijah Mitchell (ADP 42.4, 26.1 PPR) instead of Josh Jacobs (46.8, 321.3) lost 295.2. These are research-model errors/hits, not necessarily evidence that the individual scare feature alone caused the outcome.

## Weekly acquisition results
| Scope | Market+recent | Role | Role+scare | Role+scare strict early |
|---|---:|---:|---:|---:|
| 2022–24 (216 alerts/model) | 88 | 87 | 93 | 15 |
| 2025 (72 alerts/model) | 31 | 29 | 26 | 5 |
| All (288 alerts/model) | 119 | 116 | 119 | 20 |

Unresolved overall 45/46/44 for market/role/challenger. Strict early overall 23/22/20 (initial week observed below threshold and next two starter-level). In 2025 challenger Brier .057915 versus role .057369 and market .058282. Mixed results; no consistent improvement in early pickup detection.

## Decision and next phase
Do not add Scare Index as a general-purpose free agent or draft value boost. Retain the validated repeatability watchlist as a separate descriptive ceiling/opponent metric. Next, compare price-adjusted starter opportunity and expected availability, including first-year/changed-backfield path, and test the specific draft decision between two similarly available players. Separately, waiver decisions must compare an actual add to the drop's retained value over the same horizon, ideally in timestamped opt-in league data, with QB insurance and format-specific replacement levels. Benchmark against ADP/consensus and the frozen existing role models. No production score or website change.

## Reproduction
Local input archives pinned by SHA-256 (Scare player history and frontier panel, baseline/expanded draft archive receipts). Mutation checks test actual future score changes at draft and weekly boundaries. Output summary includes both periods, positions, both draft price bands, common-market comparisons, probabilities and shortlist results. This is exploratory research only.
