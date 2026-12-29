# FI-PRODUCT-004 — historical free-agent scouting and claim/drop comparison

A read-only historical extension of Weekly Outlook. It uses the same full-PPR
weekly baseline, not a new fitted claim score. User-confirmed ownership required.
The 2025 Week 12 view is newly generated; it is not 2026 or live NFL data.

| Rehearsal | Known player profiles | Numeric weekly ranks | Age present | Qualified dated chart |
|---|---:|---:|---:|---:|
| 2024 W12 | 541 | 278 | 537 | 0 |
| 2025 W12 | 639 | 297 | 633 | 575 |

2025 cutoff 2025-11-19 17:00 UTC; latest dated chart 07:15:43 UTC that day,
2,294 entries, 32 teams. Of 575 matched chart players, 501 agree with prior
recorded team, 70 have no recorded team and four disagree. 64 lack a
nonconflicting match. 2024 source has no publication timestamp; only explicitly
labeled recorded usage is shown, not a depth chart. 2025 exploratory ranges
use 2021–24 archived prior errors; range methodology is not validated for a
live or cross-era forecast. Charts and schedule are not confirmation of playing.
Unknown/missing age and opportunity records remain unknown.

The comparison requires the same position, explicitly confirmed roster/free
ownership and distinct IDs. It exposes points, estimated lower and upper-tail
ranges, recorded-game recent PPR, carries, targets, passes, 30/40-point games,
age, competition and three weeks of scheduled opponents. Opportunity change
requires all four prior calendar-week records. Disagreement or lack of chart
evidence gates any claim interpretation, and an unranked player gets no numeric
upgrade verdict. Chart-only entries are unranked. A standalone available-player
dossier is available with no roster player selected. No automatic claim,
drop, injury verification, league connection or future-role prediction.
The archived 2024 stash ranking retains its earlier mixed research findings;
no 2025 stash score is asserted.

2025 historical example, Chase Brown vs Chuba Hubbard: Brown 17.17 baseline
PPR, Hubbard 7.58, -9.60 point claim-minus-keep gap. Brown listed CIN RB1,
Hubbard CAR RB2 behind Rico Dowdle. This snapshot is not a claim about 2026
performance or which player should have been drafted in 2026.

Source: prior weekly run 52228450016, backfield depth run 50849960133, and
receipt-verified player, schedule, scoring data from the prior draft archives.
Post-cutoff chart-name mutation and target/future-week scoring mutation leave
the generated board/profile unchanged. Snapshot zip digest is pinned in
weekly_scouting.py. Reproduce using research/fi_weekly_scouting.py with source
archives, then test using tests/test_weekly_scouting.py.
