# FI-SEASON-002 — frozen outcome availability audit

**Status: exploratory, not production eligible.** [Successful run 50343655444](https://github.com/Lenardjr/NFL-Edge-/actions/runs/50343655444); evidence `data/fi_draft_research/season-availability-run-50343655444-1.json`. Sources: original 2018–25 player PPR and schedule/master artifacts; fresh nflverse weekly rosters and PFR snap counts for every season. All 16 new source downloads/schema checks succeeded. Raw input files and hashes are archived in the artifact/summary. Provider dictionaries: https://nflreadr.nflverse.com/articles/dictionary_roster_status.html and https://nflreadr.nflverse.com/articles/dictionary_snap_counts.html.

Exactly reproduced all 11,200 roster-week states and 13,440 paired contrasts from FI-SEASON-001. Original draft, waiver decisions, lineups, policies, and input PPR are frozen. No new historical availability field is used as a forecast input, and no hindsight lineup substitutions.

## Missing outcome evidence

Of 10,239 distinct starter player-weeks, 2,223 lacked a published PPR score.

| Category | Count |
|--|--:|
| roster_status_proxy | 1079 |
| unresolved_roster_team | 749 |
| unresolved_identity | 233 |
| unresolved_active_or_other_status | 128 |
| missing_despite_participation | 24 |
| corroborated_team_bye | 10 |

The stricter tier adds only 10 current/adjacent roster-corroborated scheduled byes (zero explicit all-zero snap matches in the missing cohort). The sensitivity tier additionally assigns zero to 1,079 historical INA/RES/PUP/SUS rows without matched snaps, with unique current and adjoining roster club plus completed game. No scored candidate contradicted a zero category in this cohort; absence of contradiction does not establish unavailable player's official inactive status. Positive snap but missing scoring data (24) remains unresolved, as do identity and team gaps. No all-missing-to-zero assumption.

## Common-support results (points per resolved week)

| Outcome tier | Common 8 teams | Common 12 teams | Draft increment 8 / 12 | Waiver increment after adaptive draft 8 / 12 | Integrated vs static ADP 8 / 12 |
|--|--:|--:|--:|--:|--:|
| recorded | 152 | 189 | 3.20 / 1.30 | -1.40 / -0.60 | 1.49 / 1.03 |
| corroborated | 152 | 192 | 3.20 / 1.39 | -1.40 / -0.58 | 1.49 / 1.18 |
| status_sensitivity | 350 | 509 | 3.17 / 1.29 | 1.72 / 2.40 | 7.57 / 6.11 |

Coverage 341/2,240 (15.2%) originally, 344/2,240 (15.4%) corroborated, 859/2,240 (38.3%) under status sensitivity. These are different common-support subsets, so changes reflect outcome completion *and* selection, not a causal model improvement. Even the sensitivity tier resolves zero complete 14-week integrated-vs-static comparisons. The adaptive draft increment is positive across tiers; the simple waiver increment after adaptive draft changes sign under retrospective roster-status assumptions. Do not promote the waiver rule, multiply weekly points by 14, or report championship/ESPN superiority.

## Next step

Investigate the 749 unresolved same-week roster teams, in particular teams absent from weekly roster snapshots during byes. Add independently checked previous/next same-team continuity with schedule evidence as a distinct inferred-bye tier, then validate with NFL gamebook inactive lists or equivalent dated participation records (including transactional conflicts). Repair identity crosswalk and missing-score/positive-snap cases separately. Once outcomes are sufficiently resolved, replay the *same* decisions again; only then evaluate player retention, sustained opportunity, and opponent transactions. Keep prospective pregame validation separate.
