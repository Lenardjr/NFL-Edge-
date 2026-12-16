# FI-WAIVER-001 — Initial breakout screening benchmark

Status: retrospective research; no production promotion. Successful Actions run 49864045490.

## Design locked before result inspection

2018–25 completed regular seasons, weeks 5–14 (2018–20) and 5–15 (2021–25); exclude final regular-season week from scoring horizon. Model information strictly from earlier week-labelled stats. NFL schedule verifies completed weeks but historical data publication/revisions aren't timestamp-verified. RB, WR, TE only.

- Candidate pool: at least two recorded stat weeks in previous four weeks, at least one in previous two; rank outside RB30/WR36/TE12 based on four-week total recorded PPR among players satisfying prior-history conditions. No latest-two recorded spike of at least 15 RB/WR or 12 TE PPR. These thresholds were assumed for research, not verified availability. Quiet sensitivity requires latest-two recorded scores below 12 RB/WR or 10 TE.
- Top three candidates per position per week. Five rankings: latest recorded game PPR; recent two-week recorded PPR / 2; opportunity (.65 per carry + 1.5 per target in previous two calendar weeks / 2); role growth (65% within-pool volume percentile and 35% change percentile); production gap (50% volume percentile, 25% change percentile, 25% opportunity percentile minus recent scoring percentile).
- Snap sensitivity: subset with valid snap match on every prior stat row in four-week window. Static current GSIS/PFR master crosswalk, ambiguous IDs removed. Snap-only historical rows may supplement candidate histories; players without qualifying stat histories are still excluded. Snap role score 50% role-growth score, 30% recent offensive snap volume percentile, 20% change percentile.
- Breakout endpoint: at least two of next three NFL calendar weeks with documented fantasy PPR >=12 for RB/WR or >=10 for TE. Sum documented PPR over horizon separately. Missing stat rows are not verified DNP or real zero; possible-unresolved classification if unknown outcomes could change breakout label. Bye/injury/trades may create gaps. Repeated player-week alerts and overlapping horizons are not independent.
- No historical ownership, user league free-agent list, transaction timing/FAAB or ESPN comparison. Low recent rank only substitutes for an unverified availability screen.
- Tests confirm changing all future scores, touches and snaps to 9999 or deleting those rows leaves features/rankings exactly invariant. Outcome attachment tests verify positive and unresolved cases.

## Data

18,314 candidate player-week rows, 3,245 unique player-seasons, 18,170 candidates with complete matched historical snap rows under our definition, 16,880 quiet candidates. 85 NFL decision weeks across eight seasons. 255 evaluated selections per model per position, 765 pooled; 12,240 evaluation rows including the two sensitivity pools. Downloads of nflverse weekly player stats, snap counts, schedule, master ID file recorded with SHA-256/source URLs and retrieval times; these are contemporary archival downloads, not original weekly snapshots.

## Primary results

| Model | RB documented hits | WR | TE | Total /765 | Avg next-three-week recorded PPR |
|---|---:|---:|---:|---:|---:|
| Last game points | 40/255 | 52/255 | 34/255 | 126 (16.47%) | 18.97 |
| Recent points | 55/255 | 57/255 | 38/255 | 150 (19.61%) | 21.83 |
| Opportunity | 62/255 | 60/255 | 62/255 | 184 (24.05%) | 24.14 |
| Role growth | 49/255 | 57/255 | 49/255 | 155 (20.26%) | 22.17 |
| Production gap | 53/255 | 49/255 | 51/255 | 153 (20.00%) | 20.91 |

Opportunity vs two-week recent-point baseline: +34 documented breakout selections, +4.44 percentage points, +22.7% relative, +2.31 recorded points over three weeks. RB +2.75 pp (4/8 positive seasons); WR +1.18 pp (5/8); TE +9.41 pp (8/8, equal-year +9.39 pp), +4.41 recorded points. These are descriptive comparisons, not independent trials or confirmed fantasy pickups.

2023–25 descriptive subset (not held out): opportunity 79/297 =26.60% vs recent scoring 56/297 =18.86%; +7.74 pp; +3.99 recorded points. RB 26 vs 17 hits, WR 29 vs 24, TE 24 vs 15. Quiet subgroup: opportunity 171/765 vs recent scoring 136/765. Matched-snap subgroup: opportunity 180/765 vs recent points 148/765, snap-role 159/765. Adding chosen snap/trend formula did not improve on simple volume; quiet WR role-growth 50 vs volume 49, exploratory.

## Missing outcome sensitivity

Primary opportunity selections: 184 documented hits and 198 unresolved possible additional hits (observed lower 24.05%, logical upper 49.93%). Recent scoring: 150 documented and 184 possible additional hits (19.61% to 43.66%). Bounds overlap and are not confidence intervals. Three-week recorded score is not true fantasy total if data incomplete. Missing rows can represent bye, injury, no opportunity or source gaps; no claim of full outcome resolution. Need schedule/participation/roster evidence to separate these.

## Decision

Keep simple two-week opportunity as new research benchmark, particularly TE. The eight-year consistency is promising but historical candidate availability is unverified and no prospective holdout has been run. Do not market as a validated waiver advantage. More complex role-change and snap scoring did not conclusively improve aggregate results. Next: inspect timestamped examples and repeated alerts, explicitly distinguish real sleepers from already-rostered players, test first-alert lead time and acquisition opportunities, audit missingness with historical schedule and participation, and capture prospective ownership snapshots or actual user league free agents.

## Reproduce
- Code: research/fi_waiver_breakouts.py (441964c4d9ed4ad9f95d7a6f7514b30ad7f062e4)
- Workflow: .github/workflows/fi-waiver-breakouts.yml (90937c2f75aac63c1194839998168406a8d169d7)
- Successful Actions run: https://github.com/Lenardjr/NFL-Edge-/actions/runs/49864045490
- Durable aggregate: data/fi_waiver_research/breakouts-run-49864045490-1.json
- Workflow artifact includes candidate rows, ranked picks and complete summaries.
