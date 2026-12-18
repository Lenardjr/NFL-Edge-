# FI-SEASON-006 — documented breakout probability and lead time

**Exploratory; no production promotion.** [Successful run 50362758316](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50362758316). Aggregate: `data/fi_draft_research/season-breakout-run-50362758316-1.json`.

## Frozen research design

Reproduced all 140 initial draft rooms and every focal active-baseline roster transaction in FI-SEASON-005 (1,960 roster-week states). Static opponent rosters; pre-waiver focal state, not the same-week post-acquisition state. Include RB/WR/TE available in at least half the synthetic rooms for the format, >=2 recorded prior weekly rows in last four weeks, last-week observation or previous bye exception, no 15 PPR RB/WR or 12 TE recent scoring spike. Weeks 5–12. Wednesday cutoff, six-hour completion margin, prior-week scoring and snap information only; timestamp-qualified retrospective injury report and known schedule. No skipped cutoffs. Candidate rows deduplicated within each format, season, week, player; formats and overlapping windows correlated.

Target: documented >=2 of next 3 NFL calendar weeks at >=12 PPR RB/WR or >=10 TE. Missing scores never imputed. A negative documented outcome is not necessarily true non-breakout; flags for possible unresolved positives, resolved-only sensitivity. Train format-specific fixed logistic regressions on previous seasons (2018–20 warmup, 2021–24 rolling tests); no future year fit. Outcomes assigned separately after features. 20,515 candidate-format rows / 10,694 unique player-weeks total; 11,912 test-format rows / 6,217 unique player-weeks. 3,522/11,912 possible unresolved (29.6%). Neither count represents independent observations.

## Probability model comparison (2021–24)

| Model | 8-team Brier ↓ | 8-team AP ↑ | 12-team Brier ↓ | 12-team AP ↑ |
|---|---:|---:|---:|---:|
| Historical position base rate | .06221 | .0649 | .04636 | .0495 |
| Recent PPR | .05749 | .1993 | .04382 | .1500 |
| PPR + availability | .05664 | .2203 | .04347 | .1641 |
| PPR + availability + role | .05478 | .2568 | .04249 | .1905 |

Role model also has lower log loss in both formats and lower Brier on resolved-only sensitivity (.07490 vs .07832, .05906 vs .06070); resolved-only sample is a selected cohort, not a latent event probability. Role beats recent Brier/AP in 4/4 8-team years and 3/4 12-team years (2021 slightly worse). Role beats availability Brier/AP in all eight format-year comparisons. Mean role prediction 6.90% vs observed 6.66% (8-team); 5.27% vs 4.86% (12-team). Role-model 30–50% bins: actual 34.8%/34.8%, predicted 36.8%/36.3%, n=164/66. >=50% bins only n=18/5, observed 38.9%/20.0%, predicted 56.1%/53.8%; no high-confidence promotion. Bins not independent and not independent prospective calibration.

## Equal-capacity alerts (96 per arm per format, one per position per week, 3-week player cooldown)

| Method | 8-team documented hits | 8-team before first hit week | 12-team documented hits | 12-team before first hit week |
|---|---:|---:|---:|---:|
| Recent points | 18/96 (18.8%) | 6 | 16/96 (16.7%) | 6 |
| Recent PPR logistic | 24/96 (25.0%) | 6 | 20/96 (20.8%) | 4 |
| Availability logistic | 35/96 (36.5%) | 10 | 22/96 (22.9%) | 6 |
| Role logistic | 33/96 (34.4%) | 9 | 23/96 (24.0%) | 6 |
| Raw sustained-window opportunity | 30/96 (31.3%) | 15 | 20/96 (20.8%) | 11 |

Role improves documented precision vs learned recent-PPR and raw recent PPR in both formats; availability wins 8-team precision, role wins 12-team precision by one hit. Raw opportunity is strongest at earlier-than-first-hit count, despite fewer total hits than availability/role. Role captures 33/316 and 23/213 eligible unique first-two-hit week pairs; low event recall (10.4%, 10.8%), capacity limited. Unresolved alert outcomes differ: role 11/16, availability 12/13, recent model 25/27, recent raw 24/21, opportunity 20/22 (8/12). Do not interpret documented precision as latent true precision. Historical development seasons reused; no actual platform ownership, FAAB competition, ESPN baseline, or signed prospective predictions.

## Decision and next experiment

Retain role probability scoring as a research candidate for overall conditional-on-documented-outcome ranking; retain the simpler availability ranking and raw opportunity early-warning rule separately. Not enough evidence to replace acquisition policy or claim a calibrated high-confidence live probability. Next: predeclare an early-warning vs immediate-action target, compare matched-budget precision/lead/coverage frontiers, assess probability reliability with season/player-blocked uncertainty and abstention, and freeze candidate alerts for prospective observation. Acquisition integration must be independently tested with real or competitive simulated ownership, replacement value, cadence, uncertainty and transaction constraints. The article's distinction between score, price/value, uncertainty and validation motivates this design; no sportsbook formulas applied to fantasy player utility.
