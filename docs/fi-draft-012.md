# FI-DRAFT-012 — Workload vacancy and opportunity recovery

Status: **DESCRIPTIVE_REUSED_SEASONS_NO_PROMOTION**. No live changes.

## Hypothesis and fixed scope

A previously productive, discounted incumbent may regain workload when an established competitor departs. Evaluate all 33 rebound-flagged RB/years from the prior FI-DRAFT-009/010 cohort, not a curated collection of winners. 2020–25, ADP 25–124, prior recorded history, prior 200+ PPR and 250+ opportunities in the same earlier season with at least 50-point decline (the inherited rebound definition). Event = at least 200 normalized PPR and 50 above historical market model. 168 eligible, 166 resolved, 34 events. Normalized 16-game seasons ×17/16; opportunity = pass attempts + carries + targets.

A qualifying competitor individually accounted for >=20% of the previous RB/FB team opportunities. For older cases, record pre-ADP-sample dated news of candidate team and peer(s). Status is documentary evidence on the cited date, not an assertion of complete net membership through the draft. Named peer on another team or documented release = departure evidence; all qualifying peers documented on incumbent team = retained evidence; candidate changed team is separate; no qualifying prior peer and unresolved cases separate. Source ledger was constructed for the fixed 29 2020–24 rebound candidates without consulting their season scoring outcomes in the evidence lookup. 26 source rows + 3 no-high-peer computed rows; archived sources are retrospective and human-coded, earlier source dates can miss later changes. Candidate/peer evidence dated strictly before first ADP sample date, IDs validated to qualifying peers. Unknown is not a departure. A 2023 Gordon waiver also known but not counted in Murray lower-bound row.

2025: start-date cutoff strictly before 2025-08-25 UTC; latest Aug 24 07:14:21 UTC snapshot, 225 rows including RB and FB, 32 teams. Phase 11 pinned raw depth digest validated; identity by GSIS ID and unique team; ambiguous/absent prior peers unknown. Known different team on snapshot = departure evidence. No target-year scoring used to assign status. The narrower automated test covers **all** 21 discounted prior-history RBs in 2025, 20 resolved. Two high-share-departure + RB1 cases. Incoming context = prior-year RB/FB opportunities on other teams for uniquely identified peers on current snapshot. Net difference = outgoing known prior opportunities minus incoming known prior opportunities; no future workload assignment; ignores rookies/no-prior-history and availability. Other smaller peer departures are included for net context but do not individually clear the >=20% rule.

## Results

| Cohort | Event / slots | Mean surplus | Mean opp change | +50 opp |
|---|---:|---:|---:|---:|
| All eligible | 34/168 (166 resolved) | -0.31 | -18.10 | 39 |
| All rebound | 8/33 | +3.63 | -7.33 | 9 |
| Documented high-peer departure | 0/6 | -16.98 | -11.04 | 1 |
| Documented high-peer retention | 4/14 | +19.19 | +18.04 | 5 |
| Candidate moved | 3/9 | +7.80 | -21.74 | 2 |
| No high peer | 1/3 | -7.33 | -104.48 | 0 |
| Unknown | 0/1 | -95.26 | +81 | 1 |

Six departure cases: Gordon (2021), David Johnson (2021), Robinson (2022), Javonte Williams (2023), Stevenson (2024), Ekeler (2025). Gordon exceeded market by 56.15 but fell short of 200 PPR (195.1); Williams added 206 opportunities but scored 179.2. 0/6 does not establish a zero true probability; small reused sample and imperfect evidence.

2025 all 21: 5/21 slots (20 resolved), +3.75 mean surplus. 2/21 criteria (documented high-share departure and RB1; both known net context positive): Jaylen Warren 217.1 PPR / 147.44 market (hit), Austin Ekeler 13.1 / 143.41 (miss); -30.32 average surplus. The strict rebound + vacancy + net positive rule selected Ekeler only, 0/1. Earliest five ADP baseline 1/5, -40.53 mean surplus. Not a like-for-like selection count and one year only: no superiority conclusion.

## Case diagnostic: 2025 vs 2026 Hubbard and 2026 Brown

| Context | Hubbard entering 2025 | Hubbard entering 2026 | Brown entering 2026 |
|---|---:|---:|---:|
| Own prior opportunities | 304 | 173 | 320 |
| Prior RB/FB room | 433 | 483 | 445 |
| Known outgoing peer opportunities | 102 | 287 | 0 |
| Known incoming peer prior opportunities | 284 | 15 | 0 |
| Net context (not allocated touches) | -182 | +272 | 0 |
| Snapshot position | RB1 | RB1 | RB1 |

2025 Panthers agreed to terms with [Rico Dowdle on Mar 12, 2025](https://www.panthers.com/news/panthers-agree-to-terms-with-running-back-rico-dowdle-free-agency), bringing in 284 prior opportunities. In 2026 Pittsburgh [signed Dowdle March 13](https://www.steelers.com/news/steelers-sign-dowdle); 286 of Carolina's 483 prior opportunities were his (one more departed opportunity from another identified peer). Same Aug 29 2026 snapshot as previous phase: 32 teams, 219 RB/FB rows. This differentiates possible role recovery from an already-heavy incumbent workload. The user-selected 2026 example is retrospective, not evidence of predictive performance. No target-year outcomes used in 2026 feature calculation.

## Decision

Do not promote the simple departure rule or net-context adjustment. The 2025 pilot illustrates why incoming competition and player availability matter; a re-entry opportunity must be reconciled with role rank, prior per-opportunity effectiveness, and available/healthy-game evidence. Next: reconstruct expected opportunity allocation as scenarios including new recruits (rookies and veterans), prior participation, and efficiency; compare with simple projected-volume baselines on qualified histories and carry evidence provenance to Draft Desk. A date-qualified multi-year roster dataset is still needed for broad automated claims.

## Reproduction

GitHub Actions run [51114912179](https://github.com/Lenardjr/NFL-Edge-/actions/runs/51114912179), job 157844779863, artifact 17571126226. CI summary matched local summary exactly. Committed manifest `data/fi_draft_research/vacancy-run-51114912179-1.json`.
