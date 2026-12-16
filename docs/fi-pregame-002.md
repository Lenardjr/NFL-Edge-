# FI-PREGAME-002 — availability replication (v0.6.6)

[Research run 49716418517](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49716418517) passed. Existing full source audit remains unresolved; no production promotion.

Historical depth sources 2022–2024 expose week-labelled schemas without publication timestamps and were blocked. 2025 and 2026 had explicit timestamp fields and evaluated weeks 8–14 each. Snapshot timestamps still not independently certified. 2026 informed the backup-QB hypothesis, so the 2025 backtest is a new historical replication, not a prospective holdout.

2,407 candidate player-weeks, 2,852 matched QB decisions and 2,619 matched flex decisions (synthetic and overlapping).

| Model | MAE all | MAE recorded only | QB wins | QB net | Flex wins | Flex net |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 6.899 | 5.900 | 1431.5 | 0 | 1273 | 0 |
| component | 6.790 | 5.834 | 1448.5 | 17 | 1279 | 6 |
| position_adjusted | 6.383 | 5.673 | 1448.5 | 17 | 1276 | 3 |
| rank_adjusted | 6.264 | 5.666 | 1477.5 | 46 | 1289 | 16 |
| qb_role_adjusted | 6.157 | 5.684 | 1479.5 | 48 | 1289 | 16 |
| pooled_qb_role_adjusted | 6.203 | 5.682 | 1479.5 | 48 | 1287 | 14 |

## QB backup calibration and actual decisions

| Season | N | Observed | Rank predicted | QB-specific predicted | Rank Brier | QB-specific Brier | Rank QB net wins | QB-specific net wins |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2025 | 41 | 36.6% | 72.8% | 38.8% | 0.342 | 0.241 | 11 | 10 |
| 2026 | 30 | 6.7% | 62.9% | 16.1% | 0.376 | 0.071 | 35 | 38 |

Rank adjustment replicated: flex net +9 (2025) and +7 (2026), QB net +11 and +35. QB-role model lowers pooled all-candidate MAE 10.75% versus baseline and gains +48 QB wins vs baseline, only +2 versus rank model, with 2025 one win worse. Role-specific backup calibration improved materially in both years, but confirmed decision advantage over simpler rank adjustment is not established. Pooled prior-season model did not improve over same-season role version, and lost two net flex wins in 2026 versus rank. Retain rank and role models for prospective evaluation; no selection by test-season results. Zero-record proxy is not verified DNP/league zero.

## Input audit
- 2022: BLOCKED_SCHEMA (missing dt, pos_abb, pos_rank, team); depth SHA-256 4c64ee59666431c49cbc0a818cc3165886012cf72b545771a77c0805aa621b9c
- 2023: BLOCKED_SCHEMA (missing dt, pos_abb, pos_rank, team); depth SHA-256 583f83842590e7e7d3417e0cd9c5c9e38f8696353bb754561d80e5583d2a98cf
- 2024: BLOCKED_SCHEMA (missing dt, pos_abb, pos_rank, team); depth SHA-256 f210a33774611f7f78a89af789b61c6289a2631a21227a1a3c63c973c23588b7
- 2025: EVALUATED; depth SHA-256 f5a4aa3fa70150e810b2255200c8735a6c1cc8ff77361308ce39149345b39b4a; player SHA-256 f7b117394e1435efd368e31ed8a83fe14188c4f96d886b0e8930d986bb75bc1b
- 2026: EVALUATED; depth SHA-256 369ac1cbd9f9ef0db8c3bb9d7ba2934abd4bc93fadee5cf40493f5fe94991b8a; player SHA-256 874ccc2db421c619c59643e8e228a79b003cf256d36cfe5ea584d945ca593f81
- Schedule SHA-256 0b27985fe5f4578e75eb419d90b5bb6185e3ab4bd467775428d5b3252c1e6eac

## Limitations
- retrospective; 2026 inspired the QB hypothesis, not independent validation
- date-only and week-labelled depth charts blocked; explicit timestamps not independently certified
- zero recorded score proxy for missing rows, not confirmed DNP or league zero
- earlier-season pooling only; within-season weeks strictly prior
- fixed QB backup prior 1/10, not optimized against these seasons
- rank1 means best depth-chart position slot, not unique WR ordering
- one flex or QB choice; overlapping synthetic rosters; no external projections
- weekly bootstrap descriptive; few seasons and reused historical data
