# FI-SEASON-010 — Roster-specific backup insurance

Status: **completed, exploratory; do not promote insurance policy**. GitHub Actions [run 50810153699](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50810153699) completed successfully (job passed evaluation, upload, archive). [Aggregate receipt](../data/fi_draft_research/season-backup-insurance-run-50810153699-1.json); artifact `fi-season-backup-insurance` ID 17441443759. Local and CI reproduce the headline metrics to displayed precision.

## Design

Matched 160 simulated rooms (2021–24, all 8/12-team seats, 2/5 bench); 9,600 focal roster-week states, 43,200 paired contrasts, 99,840 manager/claim records. All 4,800 baseline/opportunity/reserve-surplus control roster-week records match the frozen FI-SEASON-009 CSV exactly (artifact ID 17440441414, SHA-256 b366c4d3f94e6d818d3652b4f4eb2f13287a3c0095e43ac4e27f35b2a7da297a). Same draft, warmup, opponents, claim priority, common shortlist and base lineup selector. Four-year reused evaluation, W5–14 scoring, W5–12 claims.

Starter-only: three-week mean forecast of legal starters. Insurance: subtract first-order estimated loss from each single uncertain starter absence, re-optimize legal lineup. Access variant reduces future (not current) expected loss with hypothetical alternative positional median of up to five unowned eligible players **outside** the common acquisition shortlist, scaled by prior focal manager claim success rate with Beta(2,2) smoothing. Only one actual claim per week; no automatic acquisitions. Fixed forecast shared by opportunity/reserve/new arms; adaptive values only in shared shortlist.

Risk estimation: 55,000 player-week-horizon records from 2018–24; 23,078 initial training observations (2018–20); rolling prior seasons only. Four NFL positions, horizons 0/1/2, at least two previous records and recent record or previous bye, known historical team scheduled, waiver timestamps checked. Four-week record continuity regular (>=3) vs limited; cell frequencies shrunk with 20 positional/horizon pseudo-observations. Team disagreement excluded for training labels; missing score row is not verified injury or inactive status. REC fallback WR with no prior NFL position. First-order model assumes reserves available beyond known blocks and ignores simultaneous absences. Access proxy is not true future waiver availability.

## Common-support mean weekly PPR delta vs baseline

| Policy | 8b2 | 8b5 | 12b2 | 12b5 |
|---|---:|---:|---:|---:|
| Opportunity | -0.296 | +1.180 | +0.185 | -0.138 |
| Reserve surplus | +1.386 | +0.759 | +0.406 | +0.474 |
| Starter only | +0.356 | +0.482 | +1.294 | +0.431 |
| Insurance | -0.275 | +0.900 | -0.677 | +0.023 |
| Insurance + access | +0.553 | +0.942 | +0.578 | +0.013 |

Recorded common support: 210/320, 254/320, 261/480, 318/480 = 1,043/1,600 (65.2%). Continuity-bye same result; extended sensitivity support 1,456/1,600. Direct insurance vs reserve surplus: -1.661, +0.141, -1.083, -0.451; access vs reserve surplus: -0.832, +0.183, +0.171, -0.461. Extended access vs reserve: -0.174, -0.119, +0.712, -0.333. Starter-only vs reserve in 12b2 positive all four years on recorded support (+0.888 aggregate) but negative one year in extended sensitivity. Pure insurance underperforms reserve in three of four configs. Access helps direct insurance in three recorded configurations, not robustly across missingness. Access vs baseline in extended 8b2 and 12b5 negative. Retain reserve surplus as existing candidate, no config policy routing learned from same four seasons.

## Decision

Retain pre-existing candidates; do not promote a universal insurance formula. Consider a distinct bench upside/latent starter-replacement opportunity model, then compare against fixed reserve surplus and starter-only, freezing candidate before independent-season or prospective evaluation. No actual ownership, FAAB, league titles, independent season or ESPN superiority tested. Correlation across synthetic rooms and repeated years makes the historical estimates exploratory. No live transactions.

Source: [research/fi_season_backup_insurance.py](../research/fi_season_backup_insurance.py).
