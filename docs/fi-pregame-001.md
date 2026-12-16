# FI-PREGAME-001 — v0.6.5

[Research run 49715707553](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49715707553). Pregame replay and artifact upload passed; overall source audit remains failed. Research only.

Weeks 8–14 2026: 1229 eligible player-weeks, 229 without a published scoring row (18.63%). All scheduled team-weeks had eligible complete-position depth snapshots and all 1,000 observed reference player-weeks were captured. Three team assignment mismatches. No recorded score is a zero-recorded-points proxy, not a confirmed nonparticipant/league zero.

| Model | MAE all | MAE recorded only | Win equivalents | Net wins | No-record flex picks |
|---|---:|---:|---:|---:|---:|
| baseline | 6.948 | 5.919 | 638 | 0 | 232 |
| component | 6.841 | 5.868 | 640 | 2 | 230 |
| position_adjusted | 6.425 | 5.746 | 640 | 2 | 225 |
| rank_adjusted | 6.262 | 5.724 | 645 | 7 | 193 |

Matched synthetic lineup trials: 1277. Rank adjustment reduces all-candidate MAE by 9.87% vs baseline. Rank vs position-only scoring-record Brier: 0.13639 vs 0.15297. Rank model gained 7 net matchups, including 5 beyond component mean, but overlapping samples and a reused single-season holdout do not establish a durable edge. Retain for independent replication; no production promotion. QB rank2plus predicted record probability 62.9% vs realized 6.7% (2/30); investigate calibration, especially structurally low participation for backup QBs. Do not fit and claim validation on the same holdout.

## Recorded rate by rank

| Position | Rank | N | Recorded | Predicted |
|---|---|---:|---:|---:|
| QB | rank1 | 156 | 92.9% | 94.1% |
| QB | rank2plus | 30 | 6.7% | 62.9% |
| RB | rank1 | 193 | 91.2% | 89.6% |
| RB | rank2plus | 113 | 65.5% | 66.2% |
| TE | rank1 | 187 | 91.4% | 94.3% |
| TE | rank2plus | 74 | 77.0% | 74.7% |
| WR | rank1 | 188 | 92.0% | 88.2% |
| WR | rank2plus | 288 | 70.1% | 78.1% |

## Limitations
- 2026 only; retrospective, previously examined season
- candidate universe from latest depth snapshot before Tuesday noon Eastern; snapshot history not independently certified
- missing published player-week row = zero recorded points proxy, not verified DNP or league score
- no timestamped injury or practice reports used; no late-week lineup changes
- minimum three prior recorded appearances and fixed position scoring floors
- rank is best position-slot rank; WR ranks do not represent unique ordinal team WR order
- earlier-week updated data could include later corrections
- synthetic overlapping matchups; six offensive starters; one flex decision
- no ESPN or sportsbook benchmark

## Raw hashes
- players_week_2026.csv: 874ccc2db421c619c59643e8e228a79b003cf256d36cfe5ea584d945ca593f81
- depth_2026.csv: 369ac1cbd9f9ef0db8c3bb9d7ba2934abd4bc93fadee5cf40493f5fe94991b8a
- schedule_2026.csv: 9a53ff27377da7eec62f11299eb82675b604c59bb368dcfe6bd1b7d2c071d793
