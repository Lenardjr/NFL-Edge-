# FI-DRAFT-011 — Backfield context and point-in-time data gate

**Status:** exploratory, reused evaluation seasons; no promotion to Draft Desk or live model.

## Provenance failure and quarantine

The FantasyFootballCalculator 12-team PPR ADP archive for Aug 25–Sep 1, 2025 contains Travis Etienne Jr. (provider ID 4863, ADP 101.2) with team NO. The verified weekly 2025 stats archive lists JAX in every recorded game. The [Saints' March 11, 2026 signing announcement](https://www.neworleanssaints.com/news/travis-etienne-jr-running-back-nfl-free-agency-2026-saints-roster-moves) confirms the later team. Consequently, the provider's archived team field cannot serve as an as-of feature, and the un-timestamped bye field is also excluded. The initial board-team feature experiment was discarded before publication or promotion. This example proves contamination of team labels; it does not establish that the dated numerical ADP field is wrong. Independent archived-price cross-checks remain desirable.

Diagnostic only: first regular-season stat team vs provider board tag among both-known RB records: 34/475 mismatches in 2018–25; 11/58 in 2025. Mismatches are NOT uniformly errors (post-draft moves can be legitimate). Target-year stats were used only in the separate diagnostic, not features. FI-DRAFT-004's source code uses last prior-year team, trades dated strictly before the ADP sample and NFL draft capital, not ADP team fields.

## Corrected model experiment

- Verify prior weekly, schedule, draft and trade archive receipts.
- Prior regular-season RB/FB opportunities (pass attempts + carries + targets; 16-game seasons scaled to 17); last prior recorded team; dated trade chain from prior regular-season end strictly before first ADP sample date. Exclude traded draft-pick rows and unresolved chains; do not infer free-agent moves, cuts, or confirmed retention from the absence of a trade.
- 256 prior team-season opportunity ledgers, trade volume conserved to the destination; previous team points per game includes defense and special teams; NFL RB top-100 peer picks as competition proxy.
- All 168 eligible RB/year slots with prior history have a usable partial room proxy; 166 resolved outcomes. Positive peer confirmed trade departures for just 9 candidates (1/33 rebound flags), incoming trade volume for 5; historical known trade-departure volume is ~1.43% of room volume. No complete preseason roster is inferred.
- Same FI-DRAFT-009/010 cohort: ADP 25–124; 2018–19 initial training; rolling forward on completed years for 2020–25 development evaluations. Event: >=200 normalized PPR and >=50 above historical market estimate; 34 observed events.
- Fixed KNN 20/40 neighbors, top 3/5 per season. Features recomputed with invalidated grading outcomes/team_proxy; invariant. No independent validation. No selection of a winning hyperparameter. No 2026 model inputs or outcomes.

40-neighbor, top-five per year:

| Variant | Hits / 30 slots | Resolved | Mean surplus among resolved |
|---|---:|---:|---:|
| market_analog | 8 | 30 | +4.21 |
| participation_age_analog | 7 | 30 | +14.83 |
| full_safe_room_analog | 6 | 29 | +6.80 |
| market_safe_room_analog | 5 | 29 | -8.78 |

20-neighbor top-five sensitivity: market 6/30 (-2.08); market+room 8/30 (-0.77); full+room 5/30 (-5.08). Unstable; not a supported improvement. No production deployment.

## Dated depth-chart source audit

[nflverse documentation](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html) describes timestamped depth charts starting in 2025; 2024 and earlier use week labels. Data loaded at an ISO timestamp is a usable archival evidence candidate, not proof of eventual workload. Audit only, not used in model fitting. The 2025 snapshot uses a latest-per-team timestamp on or before 2025-09-01 23:59:59Z; 2026 uses 2026-08-29 23:59:59Z (development case cutoff). Archive may be revised; raw receipts captured and retained. Initial CI run 50849672467 succeeded and confirmed 2025 130 RB rows / 32 teams. 2026 uncompressed archive exceeded 80 MB and was retried using compressed files.

## Next investigation

Preserve dated depth/roster snapshots, transactions (including FA signings and cuts), coach statements with publication date, efficiency and role allocation. Use 2026 Brown/Hubbard as a development diagnostic only, not a claimed out-of-sample prediction or tuning target. Build earlier-season evidence with recorded publication dates, require multi-year cohort coverage before fitting, and reserve truly unseen seasons for scoring. Do not increase confidence or recommend drafting a player on the basis of an incomplete trade-only proxy.

### Compressed source retry — successful

Run **50849960133** (job 156944047364, artifact 17458334433) replicated all local ranking and room coverage records exactly. 2024 lacked timestamps. 2025: 130 RB rows, all 32 teams, timestamp 2025-09-01 07:16:25 UTC. 2026: 198 RB rows, all 32 teams, timestamp 2026-08-29 12:56:08 UTC. Full result/receipts: `data/fi_draft_research/backfield-run-50849960133-1.json`.

### Brown / Hubbard (2026 illustrative development case)

Preseason-only evidence recovered retrospectively:

| Fact | Hubbard | Brown |
|---|---:|---:|
| 2024 opportunities | 304 | 294 |
| 2025 opportunities | 173 | 320 |
| 2024 PPR | 241.6 | 255.0 |
| 2025 PPR | 125.4 | 282.6 |
| Aug 29, 2026 archived depth rank | RB1, CAR | RB1, CIN |

In 2025, Carolina RB/FBs totaled 483 opportunities; Rico Dowdle accounted for 286 (236 carries + 50 targets = 59.2%). On [March 13, 2026 Pittsburgh officially announced Dowdle's signing](https://www.steelers.com/news/steelers-sign-dowdle). The Aug 29, 2026 depth archive lists Hubbard first, Jonathon Brooks second and Trevor Etienne third. Cincinnati lists Brown first, Samaje Perine second and Tahj Brooks third (same top three ordering as Sep 1, 2025). Brown's 2025 workload was already 320 opportunities; Hubbard's role recovery had a concrete path through a known departure, not merely a prior production peak. No claim that Dowdle's volume necessarily transfers to Hubbard, or that Brown cannot outperform; depth rank and departure are conditional evidence, and the case is outcome-informed selection, not a model prediction. The hypothesis is to reconstruct the same verified role change for all eligible players, where comparable historical as-of evidence exists.
