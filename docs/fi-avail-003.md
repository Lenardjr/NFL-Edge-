# FI-AVAIL-003 — participation and injury-source audit (v0.6.7)

[GitHub run 49717130675](https://github.com/Lenardjr/NFL-Edge-/actions/runs/49717130675) passed. Existing full source audit remains unresolved; no production modification.

2025–26 weeks 8–14, 2,407 eligible player-weeks; 409 lacked a scoring row. Of these, 32 had positive offensive snaps, one had nonoffensive snaps, and 376 had no matched snap row. All 2,407 candidate identities mapped through the unambiguous PFR/GSIS crosswalk. All 1,998 recorded-score rows had offensive snaps. Historical roster records label 158 of the 409 INA and 199 RES, 3 CUT, and 49 ACT; these are retrospective observations with unverified publication timing, not official game-day inactive proof. Five candidate snapshot-team versus actual snap-team mismatches.

| Historical injury status | N | Published scoring row | Offensive snaps | Unresolved snap outcome |
|---|---:|---:|---:|---:|
| Doubtful | 6 | 0 | 0 | 6 |
| Out | 133 | 0 | 0 | 133 |
| Questionable | 131 | 99 | 100 | 31 |
| listed_no_status | 493 | 484 | 486 | 7 |
| not_listed | 1644 | 1415 | 1444 | 199 |

133 Out and 6 Doubtful had no scoring record and no matched snap row. 100/131 questionable players had recorded offensive snaps (76.3%). These are retrospective descriptive counts, NOT validated pregame injury predictors. No injury or practice timestamps appeared in either season's actual data extract, despite the provider's dictionary documenting date_modified. NFL game-day inactive lists are distinct and not yet linked.

## First prospective capture
- Receipt UTC: 2026-12-16T04:18:35.118438+00:00; 16 upcoming games, week 15.
- 0 upcoming-game injury rows returned as of capture; no inference that players are healthy or injury-free.
- Raw injury SHA-256 9a489f1e403ffa3eeed69675bea6c4a0fcdbf6ef5fd51a5830da3278511bfe1b; schedule SHA-256 f225eb0fa08036d0c856bfa66c613383698fb1b861597cf898825acb7e355d2d.
- Pipeline archives capture manifest, raw files, exact receipt time and upcoming-only rows as workflow artifacts with 90-day requested retention. No recurring schedule configured.

## Source references
- NFL pregame procedures: https://operations.nfl.com/gameday/pre-game/countdown-to-kickoff
- NFL official inactive page: https://www.nfl.com/inactives/
- Provider injury dictionary: https://nflreadr.nflverse.com/articles/dictionary_injuries.html
- Provider schedule dictionary: https://nflreadr.nflverse.com/articles/dictionary_schedules.html

## Limitations
- snap counts establish recorded participation, not medical availability
- missing matched snap record is unresolved, never labelled DNP
- current historical master crosswalk; ambiguous keys quarantined
- historical injury and roster statuses not point-in-time predictors
- no official game-day inactive list linked yet
- prospective capture is a timestamped observation, not verified official first release
- previous synthetic scoring proxy remains unchanged; no production model promotion
