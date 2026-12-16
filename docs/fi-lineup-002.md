# FI-LINEUP-002 — unified lineup research (v0.6.4)

Research run: [49714813453](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49714813453). Unified replay and artifact upload passed; overall source audit still failed. Research only; no production promotion.

All five strategies were compared on the same 2981 synthetic candidate matchups across 2024–2026. Training residuals and dependence coefficients were restricted to earlier seasons. This is a fresh matched roster sample, not the identical FI-LINEUP-001 sample.

| Strategy | Wins | Win rate | Net wins vs baseline | Changed decisions | Brier (both candidates) |
|---|---:|---:|---:|---:|---:|
| baseline_independent | 1479 | 49.61% | -9 | 278 | 0.22961 |
| baseline_mean | 1488 | 49.92% | 0 | 0 | 0.22961 |
| component_correlated | 1487 | 49.88% | -1 | 387 | 0.22762 |
| component_independent | 1489 | 49.95% | 1 | 383 | 0.22778 |
| component_mean | 1492 | 50.05% | 4 | 268 | 0.22778 |

## Season-level net wins against baseline

| Season | N | Component mean | Component independent | Component correlated |
|---|---:|---:|---:|---:|
| 2024 | 984 | 0 | 0 | -1 |
| 2025 | 1039 | 1 | -3 | -5 |
| 2026 | 958 | 3 | 4 | 5 |

## Decision
Keep component point projection as a candidate, not a production replacement. Unified correlations marginally improved matched candidate Brier compared with independent forecasts, but lost one net matchup vs baseline and two vs component-independent. Component mean had four net wins and a descriptive weekly-block bootstrap interval including zero. No established decision advantage. Do not optimize the correlation weights against these reused test seasons. Next: prospectively available participation/roster information, larger realistic league replays, and timestamped competitor projections. Freeze evaluation criteria before new holdout data.

## Limitations
- synthetic overlapping rosters, not actual leagues
- observed participants and team assignments, not timestamped pregame inputs
- six offensive slots; one close flex choice; no DST or kicker
- fixed 50/50 forecast blend; empirical error pools; approximate shrunk Gaussian rank copula
- weeks 1-14 with three previous observed games required
- week-block bootstrap descriptive only; years reused in research
- no external ESPN or sportsbook benchmark

## Input hashes
- replication_2022.csv: `4068dff8d58e2ec31e051165c8c97d5a434029eac9dc96944f17817a4d8c1b8f`
- replication_2023.csv: `10b5a3be2c6c42baf43246b5ddfd65773b8015af6445dd11c68dde6e3142b0e6`
- replication_2024.csv: `6c31b380a3bce9adada93cad353d92a0aa7b6e49d7b59d6fe5409f00abfef68f`
- replication_2025.csv: `f7b117394e1435efd368e31ed8a83fe14188c4f96d886b0e8930d986bb75bc1b`
- players_week_2026.csv: `874ccc2db421c619c59643e8e228a79b003cf256d36cfe5ea584d945ca593f81`
