# FI-SEASON-001 — persistent roster research

**Status:** exploratory, not production eligible. Run [50342360996](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50342360996); aggregate `data/fi_draft_research/season-run-50342360996-1.json`.

## Design
- 2018–2025, weeks 1–14, every draft seat in 8-team combined WR/TE PPR (64 scenarios) and 12-team standard PPR (96 scenarios). One fresh deterministic opponent noise board per seat; all historical seasons reused.
- 160 synthetic league scenarios, five paired arms, 11,200 focal roster-week states, 224 exact prior draft replications. Every league roster retains ownership after the draft, only focal teams can pick up a free agent. ADP rules and format-specific candidate (8 market scarcity; 12 starter scarcity) are preserved. No trades, K/DST, playoffs, injury or bye availability logic, or opponent waiver competition in this stage.
- Preseason blend normalized to 17 games; weekly management uses only earlier recorded points, last four calendar weeks, a three-game preseason shrinkage weight, an absence-recency discount. Focal waiver after two observed games and >2 projected roster utility points. New players become visible only after their first prior-week observation. This is a simple sequential policy, NOT a replication of independently tested acquisition and lineup policies.
- All shared starter outcomes cancel; different starter outcomes must be recorded, or the contrast is unresolved. Missing records never become zero. Unit is points per paired resolved week; effects are not additive across different coverage subsets. Common comparison requires all six pairwise contrasts resolved, and is a sensitivity subset, not an unbiased estimator. Invariance and persistence tests passed.

## Results (points per resolved week)

| Compare | 8 teams pairwise (n/896) | 12 teams pairwise (n/1344) | 8 common (n=152) | 12 common (n=189) |
|---|---:|---:|---:|---:|
| adp_weekly vs adp_static | 0.30 (541) | 0.44 (893) | -0.31 | 0.33 |
| adaptive_weekly vs adp_weekly | 3.20 (258) | 1.72 (299) | 3.20 | 1.30 |
| adp_waiver vs adp_weekly | 1.34 (410) | 1.55 (596) | -0.07 | 0.14 |
| adaptive_waiver vs adaptive_weekly | 0.35 (409) | 0.12 (582) | -1.40 | -0.60 |
| adaptive_waiver vs adp_static | 2.81 (202) | 2.22 (261) | 1.49 | 1.03 |
| adaptive_waiver vs adp_waiver | 0.69 (410) | -0.38 (458) | 1.86 | 0.56 |

The draft-only increment survives common support (+3.20 and +1.30), the combination is positive vs static ADP (+1.49 and +1.03), but the exploratory waiver increment with the candidate draft is negative on common support (−1.40 and −0.60). Pairwise waiver deltas are slightly positive but coverage differs. Do not optimize to the common subset: it represents only 341/2,240 attempted scenario-weeks (15.2%). No scenario has a fully resolved 14-week integrated-vs-static contrast. Consequently no season wins, total-points gain or championship rates are reported.

## Decision
Keep draft candidates as research only. Do not promote the simple sequential waiver policy. First repair historical availability/coverage with date-qualified roster statuses, known bye schedules, and explicit inactive/active-zero evidence; distinguish unknown from verified zero. Re-run frozen policies on the improved input before testing opportunity-driven waiver rules, opponent transactions, retention guards, trades, and standings. Preserve no-lookahead and independent prospective benchmark gates. No ESPN or production superiority established.
