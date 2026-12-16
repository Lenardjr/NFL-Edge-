# FI-DRAFT-001 / 001A — initial preseason valuation replay

Source ADP: [Fantasy Football Calculator](https://fantasyfootballcalculator.com), [documented public ADP API](https://help.fantasyfootballcalculator.com/article/42-adp-rest-api). Results based on 12-team PPR mock drafts, not ESPN/actual-league ADP. API retrieved retrospectively; metadata draft windows ended strictly before first regular-season game. 2026 omitted: publicly available current sample includes in-season dates and season is unfinished. Current provider team labels can reflect subsequent changes and are excluded entirely. Current nflverse player master is used for normalized name+position identity only; collisions are rejected, not guessed. All outcome and receipt checksums in the aggregate archive.

## Data coverage

| Season | Mock drafts | End | First game | QB/RB/WR/TE ADP rows | Matched identity | Recorded outcome |
|---|---:|---|---|---:|---:|---:|
| 2022 | 1633 | Sep 4 | Sep 8 | 146 | 141 | 141 |
| 2023 | 3146 | Sep 1 | Sep 7 | 177 | 174 | 174 |
| 2024 | 1371 | Sep 1 | Sep 5 | 178 | 174 | 173 |
| 2025 | 8470 | Sep 1 | Sep 4 | 206 | 200 | 197 |

707 ADP player-seasons, 689 uniquely mapped, 685 with recorded regular-season totals. 2022 initial training season; 544 test rows in 2023–25. Missing outcomes are not zero-imputed. Source data captures archived as 90-day workflow artifact; branch archives aggregate only. Current player identity metadata and revised historical stats can be retrospective; this is not a prospective archived model forecast.

## Baseline and declared hypothesis

Market expectation = earlier-season positional ADP-rank kernel-smoothed mean season PPR total (exponential absolute-rank bandwidth five), using recorded outcomes only. Fixed blend = .75 market + .25 previous regular-season PPR total if available; otherwise market only. No current-season outcomes used as predictors; train earlier seasons only, evaluate next season. No parameter tuning. No verified preseason expert projection archive, replacement-level valuation, league-specific scoring, rookie-specific model, or prospective evidence yet.

| Test season | N | Market MAE | Blend MAE | reduction |
|---|---:|---:|---:|---:|
| 2023 | 174 | 58.43 | 57.38 | 1.80% |
| 2024 | 173 | 62.33 | 62.44 | -0.18% |
| 2025 | 197 | 55.48 | 54.40 | 1.96% |
| Overall | 544 | 58.60 | 57.91 | 1.19% |

468 prior-available scored rows: 59.42 to 58.61 MAE. Small descriptive improvement, no statistical or competitive superiority claim. The same players may appear repeatedly across seasons.

## 001A target-selection audit

The initial result's top/bottom ten analysis conditioned on recorded outcomes. The companion audit corrects this for target selection without reacquiring ADP: load existing artifact, select among identity-mapped players with prior production BEFORE inspecting target outcome; evaluate known outcomes only and disclose unresolved. All prior-available cohort: 472 selected, 468 resolved, 229 exceeded market, mean realized surplus -0.38. Top ten each year: 30 selected, 29 resolved, 16 exceeded market, mean surplus +11.26 among resolved. Bottom ten each year: 30 selected/resolved, 13 exceeded market, mean surplus -10.39. One 2025 top-ten outcome unresolved. Small sample; no breakout success claim.

- [Baseline run](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49807230055) — successful; `data/fi_draft_research/run-49807230055-1.json`
- [Selection audit run](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49807513556) — successful; `data/fi_draft_research/selection-run-49807513556-1.json`

Next: derive previous-season opportunity, efficiency, usage trend, missed-game/availability, age-at-cutoff and draft capital features with explicit temporal gates; audit rookies separately, train incremental model on older seasons and preserve unseen test/prospective season. Compare draft surplus, replacement value in league configurations, and actual value targets vs market and verified expert forecasts. Do not tune on these three test seasons and relabel them as unseen. Weekly ESPN benchmark is separate, still awaiting Week 15 full outcome data. No changes to production/default branch.
