# FI-SCARE-001 — Repeatable matchup-flipping upside

## Purpose
Scare classification measures repeatable extreme PPR outcomes, not draft value, availability, overall player quality, or a guarantee of a high score. Distinguish an established threat from a one-off boom and from the intensity of a proven threat at the current date.

2026 cutoff: all completed regular-season games through week 16, plus separately the first completed week 17 game (BAL at CIN, Dec 31 2026). Captured Jan 1 2027 Detroit time. Freeze the week-16 eligible universe for the partial-week update. 417 QB/RB/WR/TE with >=6 known playing games in 2026 and participation during weeks 13–16. 18 proven; 11 emerging; 388 other. This universe does not claim that injured players are available this week.

## Equation and decision rule
PPR tiers (nested): QB 25/30/40; RB and WR 20/30/40; TE 15/25/35. Let h_T count weighted documented threshold hits. Each current-season game has weight 1 except the latest eight at 1.5; prior seasons weights 0.60, 0.35 and 0.15 for older seasons. With W total weighted recorded or snap-confirmed game exposures and position-specific 2018–20 baseline p0(T), the conservative estimate is p_T = (h_T + 6*p0(T))/(W+6). Missing fantasy records contribute to game exposure but not documented successes; do not assign actual zero. An uncertainty upper bound treats every missing game as a possible threshold hit. The verified FI-EDGE-006 zero-score keys are frozen separately for 3,374 historical cases.

Scare Index = 100 * min(1, (0.30*p_big + 0.45*p_explosion + 0.25*p_nuclear)/0.40).
It is an index, not a probability. High intensity >=60, elevated >=45, moderate >=30, low otherwise. The initial high-only cutoff was too narrow for the user's stated repeatability concept; keep it for intensity, not for qualifying. The repeat gate itself was not changed: proven if >=4 explosion games in the current season OR >=6 in the captured history spanning >=2 seasons AND >=2 explosion games in the last two seasons. Emerging if not proven but >=2 current-season explosions. Else other. The weights, thresholds and priors remain research heuristics, not calibrated production parameters.

## Proven threats through week 16
| Player | Pos | Index | Current explosion games | Current 30+ | Current 40+ | History explosion games |
|---|---|---:|---:|---:|---:|---:|
| Jahmyr Gibbs | RB | 75.7 | 6 | 6 | 3 | 12 |
| Christian McCaffrey | RB | 61.3 | 2 | 2 | 1 | 24 |
| Jaxon Smith-Njigba | WR | 60.0 | 5 | 5 | 2 | 8 |
| Josh Allen | QB | 52.4 | 5 | 5 | 1 | 29 |
| Ja'Marr Chase | WR | 50.5 | 3 | 3 | 0 | 14 |
| CeeDee Lamb | WR | 45.2 | 4 | 4 | 1 | 13 |
| Bijan Robinson | RB | 41.0 | 2 | 2 | 0 | 7 |
| Trey McBride | TE | 40.2 | 1 | 0 | 0 | 8 |
| Jonathan Taylor | RB | 38.9 | 1 | 1 | 0 | 12 |
| Travis Kelce | TE | 37.0 | 2 | 0 | 0 | 18 |
| Amon-Ra St. Brown | WR | 36.3 | 1 | 1 | 0 | 10 |
| Dak Prescott | QB | 32.5 | 2 | 2 | 0 | 12 |
| Patrick Mahomes | QB | 31.0 | 1 | 1 | 0 | 20 |
| Derrick Henry | RB | 30.4 | 1 | 1 | 0 | 17 |
| Justin Jefferson | WR | 29.7 | 2 | 2 | 1 | 16 |
| Joe Burrow | QB | 29.4 | 2 | 2 | 0 | 11 |
| Josh Jacobs | RB | 26.2 | 0 | 0 | 0 | 7 |
| Justin Herbert | QB | 20.1 | 1 | 1 | 0 | 8 |

## Emerging threats
| Player | Pos | Index | Current explosion games | Current 30+ | Current 40+ |
|---|---|---:|---:|---:|---:|
| Brock Bowers | TE | 45.3 | 2 | 0 | 0 |
| Chuba Hubbard | RB | 36.6 | 3 | 3 | 1 |
| Brock Purdy | QB | 33.9 | 2 | 2 | 0 |
| Kenneth Walker III | RB | 33.4 | 3 | 3 | 0 |
| Isaiah Likely | TE | 31.0 | 3 | 1 | 0 |
| George Pickens | WR | 30.9 | 2 | 2 | 1 |
| Christian Watson | WR | 28.0 | 3 | 3 | 0 |
| Tetairoa McMillan | WR | 26.1 | 2 | 2 | 1 |
| Caleb Williams | QB | 25.3 | 2 | 2 | 0 |
| Javonte Williams | RB | 24.2 | 2 | 2 | 0 |
| Bryce Young | QB | 21.2 | 2 | 2 | 0 |

## Burrow–Chase and correlated threat
Calculate pair scores only where both players actually participated in the same NFL game on the same team. Use the same weighted empirical method with joint 50/60/70 total points and a 2018–20 joint baseline. Proven pair: >=3 joint60 current season OR >=5 joint60 across >=2 captured seasons with >=2 in the most recent two. Never multiply player probabilities as though independent.

Before week 17 Chase qualified with 14 career 30+ and 5 career 40+ games, 3 current-season 30+ games (index 50.5); Burrow had 11 historical 30+ games (index 29.4). On Dec 31 Chase scored 48.5, Burrow 32.6: combined 81.1. Chase now has 15/6 career 30+/40+ and 4/1 current 30+/40+, index 55.3. Burrow index 34.2. Pair had 3/15 joint60+ and 1/15 joint70+ before; now 4/16 joint60+ and 2/16 joint70+, including 12 joint60+ and 7 joint70+ in captured career history. Pair index 32.3 -> 38.2 and rank 3 -> 2 of 348 eligible pairs. Five proven pairs, four emerging. Pair measures joint point total, not QB-WR specific passing attribution or actual fantasy roster ownership.

## Walk-forward diagnostic
2021–25 at post-week-8 and post-week-12 cutoffs, only next four regular-season weeks. All prior data and identity joins only. Stronger control: contemporaneous positional PPG rank <= QB24/RB40/WR48/TE24; no future points used to select. Known played outcomes only for rate and Brier, with conservative all-played rate also recorded. Historical periods previously examined, not independent holdout. Repeated games/player seasons dependent.

| Period | Proven explosion rate | Emerging explosion rate | Other fantasy relevant | Scare probability Brier | Season-only rate Brier |
|---|---:|---:|---:|---:|---:|
| 2021-24 | 44/432 (10.2%) | 7/76 (9.2%) | 108/2962 (3.6%) | 0.04272 | 0.04573 |
| 2025 | 6/82 (7.3%) | 2/31 (6.5%) | 35/797 (4.4%) | 0.04415 | 0.04664 |

This is evidence of repeatability and some useful separation even among fantasy-relevant players, not proven competitive advantage. Next: validate across unseen future games, add decision-time matchup, usage, red-zone volume and QB/pass-catcher context to estimate opponent-specific explosion likelihood. Keep the structural repeatable-threat classification distinct from weekly matchup adjustment and market value.

## Data integrity
59,876 unique identified regular-season player-game rows in the 2018–2026 archive; 54,536 recorded/reconciled, 5,340 scoring outcomes unknown. Source receipts and repaired-key digest pinned. Weekly roster/PFR to GSIS IDs require unambiguous mapping; schedule verifies completed games and club. Current weekly data and snap/roster/schedule snapshot hashes saved; capture re-run fails closed if source bytes change. 2018 is history start (not necessarily player's full career). QB scoring is 4-point passing TD, default archived PPR, not IDP or custom league bonuses. Mutation test changes all post-week-16 2026 scores and verifies pre-week-17 board and stack results unchanged. No deployment or production model change.

### Reproducibility note
The first CI live-source re-fetch correctly blocked on schedule archive byte drift. The original local capture is retained; four hash-pinned compressed column/row projections of the Jan 1 data are committed (completed skill weekly rows plus matched snap identities, positive skill snaps, roster identity pairs, 2026 schedule rows). The --frozen-current path reconstructs those input projections and checks their hashes and sizes; the original source digests remain in the receipt. This reproduces the data actually used rather than pretending that a later mutable release is the same snapshot.
