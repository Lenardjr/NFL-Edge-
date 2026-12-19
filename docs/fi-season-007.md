# FI-SEASON-007 — early-warning versus near-term alert frontier

**Exploratory; no production promotion.** [Successful GitHub run 50426271973](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50426271973). Aggregate: `data/fi_draft_research/season-early-frontier-run-50426271973-1.json`. Local and Actions results match at reported precision. Verify source archive/file SHA-256; exactly replay all 960 original alert selections (5 methods × 2 formats × 96 alerts). Test scores and score-only retrospective alert ledger archived separately from outcomes.

## Design

Same 20,515/11,912 historical candidate-format rows / 6,217 unique hold-later player-weeks as FI-SEASON-006. 2018–20 training warmup, each test year 2021–24 estimates from earlier seasons only; reused development data, not external holdout. Fixed regularized logistic models on recent scoring, scoring+availability, or scoring+availability+workload. Compare raw two-week opportunity, archived models, early/near-term specific models, prespecified 50/50 percentile blend, 1 or 2 alerts/position/week with 3-week cooldown. Fixed probability thresholds abstain; variable actual count not a matched-count comparison. Each decision policy uses only scores/time keys, no labels; exact original ranking reproduction, synthetic future-label independence, cooldown and missingness tests passed.

- **Confirmed early:** W recorded below position threshold, W+1 and W+2 both qualifying. If W missing, cannot verify early timing even if the following pair is documented.
- **Immediate:** W qualifying and at least one of W+1/W+2 qualifying.
- Prior documented outcome: union of immediate and broad early, not all true breakouts. 8 team: 99 confirmed early, 124 broad early, 25 unknown timing; 12 team: 66, 89, 23. Confirmed-early possible unresolved 1,061/6,217 and 994/5,695. 3,522 total unresolved original documented target. No imputation. 
- Alert scores are probabilities of documented labels, not calibrated estimates of true performance or a recommendation to acquire. The synthetic pool availability criteria and static opponents inherited from 006.

## Probability ranking (all test rows)

| Model | 8-team early AP | 12-team early AP | 8-team immediate AP | 12-team immediate AP |
|---|---:|---:|---:|---:|
| Recent points model | .0404 | .0235 | .1441 | .1101 |
| Availability model | .0574 | .0344 | .1614 | .1240 |
| Workload model | .0664 | .0423 | .1783 | .1326 |

Early Brier recent vs role .015504→.015237 / .011415→.011299; immediate .042158→.040998 / .030730→.030254. Lower errors for both role models overall. Separate player-block and season-block resampling of paired squared errors; 8-team role-vs-recent/availability 5–95% descriptive sensitivities below zero for both targets. 12-team role-vs-recent season-block intervals include zero for both targets, role-vs-availability immediate interval includes zero for both block dimensions. Four test seasons, overlapping horizons, no joint-cluster confidence or claim of significance. High estimated probability bins sparse/overconfident: early predicted >=20%, 0 of 4 / 0 of 2 confirmed; immediate >=30% bins 16/72 and 5/29 documented, not high-confidence eligibility.

## Matched-capacity watchlist

| Method | 8-team confirmed early | 12-team confirmed early | 8-team any documented | 12-team any documented |
|---|---:|---:|---:|---:|
| Recent points, k1 | 4/96 | 4/96 | 18/96 | 16/96 |
| Raw opportunity, k1 | 10/96 | 8/96 | 30/96 | 20/96 |
| Early workload model, k1 | 5/96 | 5/96 | 36/96 | 26/96 |
| Immediate workload model, k1 | 10/96 | 4/96 | 27/96 | 20/96 |
| Archived availability, k2 | 19/192 | 10/192 | 55/192 | 36/192 |
| Early availability model, k2 | 15/192 | 15/192 | 56/192 | 43/192 |
| Recent points, k2 | 10/192 | 9/192 | 36/192 | 29/192 |

Opportunity broad counts 15/11 from 006 reduce to 10/8 confirmed, because 5/3 had uncertain W scoring. Cheap opportunity ranks beat role-specific top-1 alert for confirmed lead in both formats, tie immediate-role top-1 in 8 team. Precision and ranking quality differ; early workload direct targets improve average precision globally but do not improve tight watchlist lead. Wider capacity results are exploratory; cooldown changes selections, k2 is not nested k1 and costs twice the slot budget. No single model or alert cap promoted.

## Abstention/near-term review

Original role model over any documented target: k1 no gate 33/96 (34.4%) / 23/96 (24.0%). At 30% predicted cutoff 28/71 (39.4%) / 13/43 (30.2%); at 40% 20/43 (46.5%) / 3/15 (20.0%). Alerts foregone 25/53 and 53/81; missing-label cohorts differ. Gates may help but 40% result fails to generalize across formats. No new optimal threshold declared; fixed gates are compared on reused historical test years.

Stage follow-up: raw opportunity top-1 watch through week 11 (84/format), then next recorded cutoff only, if still eligible. 58/59 remain eligible. Watch yielded 10/7 confirmed early discoveries. At next-week immediate probability cutoff >=10%, 40/28 confirmations retain 8/5 of 10/7 early discoveries; >=20%, 19/11 retain 3/0; >=30%, 9/3 retain 2/0. Confirmation implies **one week delay**, potentially losing valuable timing; disappearance from candidate pool has multiple reasons. Score is not replacement value or league acquisition benefit.

## Decision / next step

Keep raw opportunity as a compact early-watch research reference; keep availability and workload models for wider ranking and separate near-term prioritization. Do not promote the learned early model as top-1 signal or assume higher threshold improves results. Retrospective evidence does not establish ESPN advantage. Next pre-register a roster-utility pickup decision experiment: watch-only vs active baseline, one capped conditional pickup, marginal starter/bench value over replacement, drop cost, roster/league format, competing claims and abstention. Evaluate common-support realized PPR and lead; freeze future score-only predictions at as-of cutoff before observed outcomes with separate actual-platform ownership/projection baseline if collected. Current archive does not contain prospective data, actual ownership or FAAB. No live add/drop changes.
