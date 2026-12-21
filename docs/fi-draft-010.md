# FI-DRAFT-010 — Separate prior role contraction from participation decline

Exploratory research; no production promotion. Follows FI-DRAFT-009. Same fixed candidate universe (discounted RB ADP 25–124, prior recorded history, 2020–25 evaluation), labels (season PPR >=200 and >=50 above archived market projection, volume >=250 normalized opportunities), train years and ranking/analog controls. Prior control predictions locally replicated exactly on 1,848 model-player-season rows.

## Evidence construction

- Verify season availability run 50343655444 manifest against committed JSON; all 16 source weekly roster/snap digest receipts 2018–25, master and schedule receipts, and 11 weekly scoring files from 009. Map unique PFR-to-GSIS player identity. Validate snap team/game, finite nonnegative counts and share, one row per player/week. Current unique team and adjacent roster snapshot plus scheduled team game for roster status proxies. Positive recorded opportunities with missing positive offensive snap evidence are conflicts, not proof of absence.
- 767 historical participation player-seasons, 13,532 audited player-week rows (includes unresolved/no corroborated game). 168 eligible player-seasons, 166 resolved targets, 168 recent participation evidence coverage, 161 both recent and highest-volume prior peak coverage, 168 birth-date-based Aug 1 age. 33 rebound flags, 28 recent+peak coverage.
- Conservative participation field eligibility: unique snap ID, >=14 corroborated roster game-weeks/status weeks, no invalid snap rows/positive-opportunity conflicts, >=1 observed positive offensive game. Missing rows remain unresolved, not DNP or zero. Offensive games normalized 17/16 in older seasons; mean snap share conditional on observed positive offensive games.
- Rebound flag remains exactly 009 (same earlier season lag two/three with >=200 points, >=250 opportunities and >=50 point drop vs recent). Profile uses prior highest-opportunity season; classification thresholds locked before outcome grading:
  - reserve associated: >=3 fewer observed offensive games than peak and >=3 reserve/PUP game-week proxies.
  - other participation drop: >=3 fewer offensive games without sufficient reserve evidence.
  - role contraction: <3 fewer observed offensive games and >=15 percentage point conditional share decline or >=20% decline in opportunities per observed offensive game.
  - other/mixed, unresolved where coverage or earlier peak requirement not met.
  - These describe observed proxies, not injury diagnoses, reasons or causal mechanisms.
- Age, participation metrics, or both added to existing three-year analog feature groups; fixed K20/K40, top 3/top 5. Missing participation for 2018 training handled by same train-only imputation/flags. No 2026 data. Target-year raw participation mutation and prediction outcome-invariance checks passed.

## Diagnostic outcomes

| Rebound flags only | Resolved | Successes | Mean realized surplus |
| --- | ---: | ---: | ---: |
| role contraction | 9 | 4 | +46.85 |
| reserve associated | 8 | 1 | -38.88 |
| participation drop other | 6 | 1 | -7.63 |
| other or mixed | 4 | 1 | +16.67 |
| unresolved | 6 | 1 | -1.95 |

Non-rebound group 26/133. Role contraction hits: 2021 Leonard Fournette and James Conner, 2023 David Montgomery, 2025 Travis Etienne Jr. Very small correlated sample; 2021 accounts for half the successes. No causal or independently validated hit-rate claim.

## Watchlist ablations, K=40, top five per year (30 slots)

| Strategy | Successes | Resolved | Mean realized surplus |
| --- | ---: | ---: | ---: |
| Market analog | 8 | 30 | +4.21 |
| Three-year analog | 6 | 29 | +5.81 |
| Participation added | 7 | 28 | +11.02 |
| Age added | 8 | 30 | +12.05 |
| Participation + age | 7 | 30 | +14.83 |

Combined K20 only 5/30 successes, +1.40 mean surplus, not stable superiority. K40 combined event Brier 0.1690 vs market 0.1720 and recent analog 0.1680. No model promoted. Use as exploratory candidate evidence and preserve 009 controls.

## Development examples

2025 draft inputs: Travis Etienne Jr. age 26.51, 15 recent observed offensive games vs peak 17, snap share 53.93% vs 73.35%, 0 reserve/PUP proxies; role contraction. Austin Ekeler age 30.21, 12 vs 17 observed offensive games, 52.67% vs 61.53%, 4 reserve/PUP proxies; reserve-associated. These are retrospective examples, not retrospective selections presented as real-time forecasts.

Prior-only historical context for 2026 user case (not in modeling or scored):
- Hubbard 2024: 15 games with positive offensive snaps, average 77.33% share in those games, 304 opportunities, 241.6 PPR. 2025: 15 games, 45.80% share, 173 opportunities, 125.4 PPR. Not evidence that he was healthy all year.
- Brown 2024: 16 games, 62.75% share, 294 opportunities, 255.0 PPR. 2025: 17 games, 66.59%, 320 opportunities, 282.6 PPR.
- Hubbard's lower snap share and opportunity volume despite equal observed offense games make role recovery a relevant scenario to investigate before 2026. Need dated offseason role/competition/health evidence; not proof it was predictable. No 2026 outcome or prediction enters study.

## Next
Expand role recovery test across wider RB price bands and build timestamp-qualified offseason backfield/role evidence, separating evidence of opportunity regained from generic previous-peak extrapolation. Fixed phenotype is a hypothesis; no threshold tuning on 2026 case. Record false positives and uncertain eligibility. Keep Draft Desk and Game Engine unchanged until evidence supports promotion.

## CI
Successful run https://github.com/Lenardjr/NFL-Edge-/actions/runs/50847702095, artifact 17458336064 (participation_seasons.csv, participation_weeks.csv, player_profiles.csv, predictions.csv, watchlists.csv, summary.json). Committed exact aggregate data/fi_draft_research/participation-run-50847702095-1.json.
