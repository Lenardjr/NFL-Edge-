# FI-EDGE-005 — Outcome coverage and availability audit

**Verdict:** sensitivity to missing scores is material. Do not promote the waiver opportunity blend or drop-protection rules to production. The 8-team opportunity hypothesis remains worth studying, but its 2025 direction flips under broader roster-status assumptions. 12-team recent-value remains the research control, not a proven optimum.

## Frozen design and provenance

- 2018–2025, weeks 5–14: 41,002 unique player-week outcome keys in the union of the FI-EDGE-004 three-week retention panel and FI-EDGE-003/004 selected starters. The retention panel has 32,237 overlapping windows and 20,349 previously scored windows (2021–25).
- No re-fitting, weights, acquisitions, ownership, rosters, or starters changed. FI-EDGE-003 4,000 and FI-EDGE-004 5,000 frozen focal lineup states. All 10,000 and 12,000 original pair/tier rows reproduced. Shared starters cancel in pair comparisons; a calculated pair does not imply both complete lineups are known. Exact recorded values always override any zero inference.
- Archived sources: initial draft archive run 49807230055/artifact 17003184561; expanded 49856068945/17027615967; role and trades 49859236730/17027799441; weekly rosters and snaps 50343655444/17247299929; injury/schedule continuity 50346430938/17248043819; frozen replays 52444067491/18113075549 and 52445611738/18112868809. Source manifests and file hashes checked. 2025 injury archive lacks publication timestamps; report status is retrospective only.
- Outcome tiers: recorded only; original adjacent-scoring inferred bye (exact parity only); strict corroborated zero/all-snaps or current and adjacent club bye; inferred continuity bye (missing entire club snapshot, matching contracted adjacent rosters, schedule, independent ID, no archived trade conflict); dual OUT plus inactive roster sensitivity; extended status/OUT sensitivity. The latter two are NOT official game-day inactive lists; even continuity cannot rule out unrecorded non-trade transactions. Do not use these inferred outcomes as pregame data.

## Missingness

| Pool | Unique keys | Recorded | Strict | Continuity bye | Dual report sensitivity | Extended sensitivity |
|---|---:|---:|---:|---:|---:|---:|
| All 2018–25 | 41,002 | 23,897 | 23,932 | 27,801 | 29,052 | 33,881 |
| Selected starter union 2021–25 | 3,415 | 2,929 | 2,929 | 2,966 | 3,116 | 3,348 |

17,105 missing in the full union: 3,426 with positive snaps, 5,891 with inactive/reserve roster status proxy, 3,528 active/other status unresolved, 4,141 unresolved current club, 53 unresolved identity, 31 unresolved team change, 34 corroborated byes and 1 explicit zero-snap row. No nonzero recorded scores conflicted with strict/continuity/dual zero evidence. Example: 2025 W8 Quentin Johnston had 38 offensive snaps but no weekly PPR record in the frozen source. His game remains unresolved at every tier (not assumed zero). The raw weekly stat feed may omit players with no credited fantasy events, but snaps alone cannot establish that.

In 2025 the frozen retention panel's 4,141 windows include 457 documented positives (unchanged); 1,783 initially uncertain negative/positive labels. Continuity resolves 400, leaving 1,383; dual sensitivity resolves 634, leaving 1,149; extended sensitivity resolves 1,170, leaving 613. On each tier's resolved sample the original model vs positional baseline Brier is 0.1095 vs 0.1603 (recorded), 0.0983 vs 0.1393 (continuity), 0.0946 vs 0.1297 (dual), 0.0830 vs 0.1124 (extended). Changing sample is not improved model accuracy; no retraining. Prior full-sample documented-target Brier is a different estimand and includes uncertain negatives.

## Opportunity versus recent-value control (FI-EDGE-003)
Mean incremental PPR per focal roster-week over common resolved comparisons across all four policies; each cell mean / common n. Total possible 320/80 for 8-team, 480/120 for 12-team.

| Format / time | Recorded | Continuity | Dual sensitivity | Extended sensitivity |
|---|---:|---:|---:|---:|
| 8 combined 2021–24 | +0.946 / 234 | +1.010 / 240 | +1.175 / 258 | +0.639 / 310 |
| 8 combined 2025 | +0.667 / 52 | +0.667 / 52 | +1.182 / 60 | -0.508 / 72 |
| 12 standard 2021–24 | -0.308 / 315 | -0.196 / 319 | +0.866 / 357 | +0.410 / 449 |
| 12 standard 2025 | -1.055 / 78 | -0.976 / 80 | -0.961 / 97 | -0.414 / 120 |

Strict tier is identical to recorded in starter universe. 2025 8-team pair-specific counts/means are identical for this pair. The 20 newly resolved extended 2025 8-team weeks average -3.563; the eight dual-report additions average +4.535. All original resolved outcomes unchanged. Broader assumptions both increase coverage and selectively admit different comparisons; direction is not robust. 12-team 2021–24 flips in the other direction, while 2025 stays negative. No significance or real-league win-rate claim.

## Drop protection (FI-EDGE-004)
Learned protection versus format reference; common resolved comparison sample across all five arms. Mean / n.

| Format / time | Recorded | Continuity | Dual sensitivity | Extended sensitivity |
|---|---:|---:|---:|---:|
| 8 combined 2021–24 | -0.533 / 224 | -0.562 / 230 | -0.472 / 251 | +0.188 / 310 |
| 8 combined 2025 | +0.488 / 41 | +0.476 / 42 | +1.475 / 53 | +1.074 / 70 |
| 12 standard 2021–24 | -0.079 / 270 | -0.019 / 279 | -0.056 / 327 | +0.221 / 447 |
| 12 standard 2025 | -0.124 / 64 | -0.164 / 65 | -1.044 / 88 | -1.137 / 120 |

No protection rule robustly improves both formats and periods. Anchor protection particularly weak in 8-team. All original decisions retained. 2025 has already been examined repeatedly and is not an independent future holdout. Repeated room-weeks share players and are dependent.

## Next priority
Obtain independent play-by-play or complete game-level scoring/official inactive evidence with versioned source receipts, reconcile score components against existing recorded PPR (including lost fumbles, conversions and return TDs where scoring rules require them), and resolve the high-participation missing records before fitting new weights or using zero labels. Separately audit exact decision-time provenance for availability information. Keep retrospective evidence out of features. No website change, recommendation promotion, or live claims.
