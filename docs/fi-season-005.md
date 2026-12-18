# FI-SEASON-005 — persistent acquisition and soft retention

**Status: exploratory, not production eligible.** [Successful run 50359412473](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50359412473); aggregate `data/fi_draft_research/season-acquisition-run-50359412473-1.json`.

## Design

Seven seasons 2018–24, 140 synthetic focal league scenarios (all seats in 8- and 12-team formats), weeks 1–14. Exactly reproduced 140 prior candidate draft rosters and 4,220 prior player-week outcome evidence records. 7,840 persistent roster-week states, 31,360 paired contrasts over four outcome tiers. Two roster-weeks excluded for retrospective team contradictions. 2020 W13 transactions skipped for both formats because prior game not completed by Wednesday cutoff.

All four managers get identical initial candidate draft, opponent ownership, availability evidence, horizon, positional shortlist rule, and simple rolling baseline lineup forecasts. Opponents retain drafted players; no opposing waiver claims, FAAB or transactions. Focal one acquisition maximum/week after two completed observations, last-week observation or prior documented bye exception. Wednesday noon Eastern cutoff, 15-minute report margin, six-hour prior-game completion buffer. Three-calendar-week average projected lineup utility with byes, 20% bench credit, current timestamp-qualified OUT only. Minimum gain >1 projected utility point/week.

- Active baseline: existing prior-score/shrinkage forecast.
- Opportunity: 25% blend of fixed two-game sustained opportunity proxy (65% average +35% minimum of weighted 0.65 carries +1.5 targets; QB 0.42 attempts +0.65 carries).
- Retention: base acquisition forecast with soft drop penalty for depressed preseason value, scaled by earlier recorded-game evidence; 0.75-point penalty for dropping a recently acquired player within one week.
- Opportunity-retention: both.
- Same kickoff-aware simple lineup forecasts across all policies; forecast differences affect acquisition only. All outcome evidence attached after decisions.

## Common-support points per resolved week (n)

| Outcome tier | Contrast | 8 teams | 12 teams |
|---|---|---:|---:|
| continuity_bye | opportunity vs active_baseline | 1.27 (614) | 0.44 (948) |
| continuity_bye | retention vs active_baseline | 0.19 (614) | -0.27 (948) |
| continuity_bye | opportunity_retention vs active_baseline | 0.40 (614) | 0.27 (948) |
| continuity_bye | opportunity_retention vs opportunity | -0.86 (614) | -0.17 (948) |
| dual_report_sensitivity | opportunity vs active_baseline | 1.27 (614) | 0.44 (950) |
| dual_report_sensitivity | retention vs active_baseline | 0.19 (614) | -0.27 (950) |
| dual_report_sensitivity | opportunity_retention vs active_baseline | 0.40 (614) | 0.30 (950) |
| dual_report_sensitivity | opportunity_retention vs opportunity | -0.86 (614) | -0.14 (950) |
| extended_sensitivity | opportunity vs active_baseline | 1.67 (711) | 0.86 (1118) |
| extended_sensitivity | retention vs active_baseline | 0.07 (711) | -0.39 (1118) |
| extended_sensitivity | opportunity_retention vs active_baseline | 0.74 (711) | 0.30 (1118) |
| extended_sensitivity | opportunity_retention vs opportunity | -0.92 (711) | -0.56 (1118) |
| recorded | opportunity vs active_baseline | 1.27 (614) | 0.42 (947) |
| recorded | retention vs active_baseline | 0.19 (614) | -0.27 (947) |
| recorded | opportunity_retention vs active_baseline | 0.40 (614) | 0.21 (947) |
| recorded | opportunity_retention vs opportunity | -0.86 (614) | -0.21 (947) |

Opportunity only beats active baseline on all common-support tiers, +1.27/+0.42 using recorded scores and +1.27/+0.44 with inferred bye completion. Common inferred-bye support 1,562/1,960 (79.7%). Extended sensitivity adds assumptions and yields +1.67/+0.86; do not interpret as new model improvement. Pairwise inferred-bye opportunity advantage +1.46 (662/784), +0.57 (1,019/1,176); positive calendar-year means 7/7 and 4/7 respectively; overlapping scenarios not independent. Fully resolved 14-week opportunity vs baseline contrast just 14/56 and 17/84 in inferred-bye tier, mean +2.62 and −12.23 total PPR; not robust season-long evidence. Extended sensitivity yields 41/56 and 62/84 fully resolved, but assumptions are not verified inactivity.

## Retention and pickup diagnostic

Opportunity-only moves 650/986 in 8/12 team formats; combination 641/985. Recent reversals within one week fell 31→11 and 28→8. However combination loses −0.86/−0.17 points/week vs opportunity-only on inferred-bye common support, and −0.92/−0.56 extended. Do not promote the soft penalty as implemented. Aggregate field `drafted_drops` means drops of **preseason board-listed** players, including subsequently acquired players; it is not a count of original draft picks dropped. Nearly weekly transactions reflect shallow synthetic benches and noncompetitive waivers; this is not a prescription to make a waiver move each week.

Post-decision breakout diagnostic: selected add averages >=3 PPR more over next three calendar weeks than last two recorded games; only fully resolved adds and pickups through week 12. Inferred-bye tier opportunity vs baseline 8 team = 6.84% (468 resolved pickups) vs 5.91% (457); 12 team = 5.92% (693) vs 6.72% (729). Different selected cohorts with different coverage, not causal or prospective breakout validation. Same-position-group 3-week add-minus-drop mean +10.51 vs +7.58 in 8 teams, +9.71 vs +10.17 in 12 teams on respective resolved moving cohorts. 
## Decision

Retain opportunity-only acquisition as a candidate for further research, particularly shallow 8-team combined format. Retention guard in this form reduces churn but costs scoring, do not promote. Breakout hit-rate improvement is weak/mixed; next define a *separate* time-qualified candidate-level breakout prediction task, evaluate event-level precision/recall and lead time against recent-PPR and availability baselines, then integrate calibrated signals into genuinely competitive waiver rooms with transaction limits. No new production recommendation, championship odds or ESPN superiority. Retrospective injury report modified timestamps not independently certified first publication, inactive status proxy remains sensitivity only.
