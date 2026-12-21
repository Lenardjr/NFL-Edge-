# FI-DRAFT-009 — Discounted RB historical rebound and analog watchlist

Status: exploratory, no promotion. Follow-up to the Brown/Hubbard 2026 development case and FI-DRAFT-008 pair-level reversal tests. Goal: find distinct player-seasons with plausible upside, without requiring the cheaper player to be selected in round two.

## Protocol

- Source: verified role archive run 49859236730, original and expanded ADP/weekly archives. Verify 11 weekly source SHA-256 receipts (2015–25), same-season grade and prior normalized totals/volume/record counts. Reconstruct 3 preceding years only. 16-game-era points/volume/records are scaled to 17-game equivalent.
- Fixed discounted RB universe ADP 25–124 inclusive, matched prior-season scoring history required. Evaluations 2020–25, expanding training from 2018 (2018–19 initial training). 201 evaluated ADP rows, 168 with recorded prior history, 166 resolved target outcomes; 34 major draft-value events.
- Event: total PPR >=200 and >=50 above the archived market-derived expectation. Workload event: >=250 season-equivalent opportunities (rushing attempts, targets and passing attempts consistent with previous research definitions). No rookies or missing prior-season-history predictions. 2026 not used or fitted.
- Controls: earlier ADP; existing blended projected surplus; points in highest-opportunity season among three preceding seasons minus market forecast (peak surplus). New analog models: price alone; price + recent usage/efficiency/role; price + recent + 3-year history; price-independent recent + role + history. Fixed 20/40 nearest earlier player-seasons, scaling/imputation on train only, explicit missing flags, equal group weights. Historical analog outcome frequencies and 20th/50th/80th percentiles are not calibrated odds. Target-year outcome mutation and raw target-year volume mutation invariance passed. 
- Top 3 and top 5 per year selected before outcome availability known; unresolved slots retained in denominator in conservative hit rates. Compare event hits and realized surplus; report Brier/coverage and yearly breakdowns separately. Correlated players and reused seasons, no independent validation.

## Results (hits/selected slots)

| Strategy | Top 3 | Top 5 |
| --- | ---: | ---: |
| Earliest ADP | 4/18 | 7/30 |
| Blend surplus | 1/18 | 6/30 |
| Peak surplus | 6/18 | 6/30 |
| Market analog 20 | 4/18 | 6/30 |
| Market analog 40 | 5/18 | 8/30 |
| Recent analog 20 | 2/18 | 3/30 |
| Recent analog 40 | 4/18 | 7/30 |
| Three-year analog 20 | 4/18 | 5/30 |
| Three-year analog 40 | 4/18 | 6/30 |
| Price-independent analog 20 | 1/18 | 1/30 |
| Price-independent analog 40 | 2/18 | 5/30 |

Peak top-3 resolved 17/18, mean realized surplus +15.8 PPR vs -26.3 for blend (17/18 resolved each), but peak top-5 only +3.4, blend +3.5. Market-only K40 top-5 captured more events. The stronger apparent top-3 result is exploratory, not a tuning or promotion rule. The three-year K40 event Brier 0.1690, recent K40 0.1680, market K40 0.1720. 20th–80th nominal interval coverage only 50–54.2% (versus nominal 60%), not sufficient calibration. 
Transparent rebound flag: same earlier season (lag two or three) >=200 points and >=250 opportunities and >=50 more points than most recent season. 33 flagged, 8 successes (24.24%) and 11 reached 250 opportunities; unflagged 133 resolved, 26 successes (19.55%), 29 reached 250 opportunities. Small difference; not an injury designation or causal evidence. 

## Examples from the fixed 2025 peak-surplus top 3

| RB | ADP | Recent PPR | Earlier peak PPR | Market expected | Actual | Status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Austin Ekeler | 84.3 | 132.3 | 372.7 | 143.4 | 13.1 | False positive |
| Travis Etienne Jr. | 101.2 | 130.2 | 282.4 | 135.6 | 253.9 | Hit |
| Joe Mixon | 113.3 | 240.5 | 267.0 | 128.8 | unresolved | No assumed zero |

Same historical shape can identify valuable rebounds and substantial misses. Source archive outcome, not contemporaneously issued model picks. Prior scoring record count does not prove injury/unavailability or causal reason for decline.

## Next research direction
No model replaces Draft Desk or existing Game Engine. Audit previous-season reasons for decline using source-verified weekly roster and snap history (already archived in season availability study), distinguish observed reserve/limited participation proxies from declining workload at similar participation. Then test timestamp-qualified offseason competition, age as-of draft, and role scenarios. Preserve missing and contradictory evidence; do not treat reserve status as medical diagnosis or 2026 outcome as pre-draft input. Only independently validated improvements warrant promotion.

## Evidence
Actions run https://github.com/Lenardjr/NFL-Edge-/actions/runs/50846261095 passed. Artifact 17456972403 contains player_features_and_grades.csv, predictions.csv, watchlists.csv, summary.json. Committed exact CI aggregate: data/fi_draft_research/misvaluation-run-50846261095-1.json.
