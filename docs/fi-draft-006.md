# FI-DRAFT-006 — Adaptive draft decisions

Status: exploratory; no production promotion. Policy implementation committed before this run, but motivated by results on the same 2018–25 seasons in FI-DRAFT-005. The new noise panel is not a holdout of player outcomes.

## Design

Compare ADP, market positional scarcity, early scarcity (scarcity in rounds 1–3; ADP afterward), format hybrid (same early rule, also scarcity in rounds 7+ for eight-team format), and starter scarcity (scarcity until all mandatory starter and flex slots are rostered, then ADP). The 12-team format hybrid intentionally equals early-only and exactly reproduces its picks.

Use existing simulator's common market information, roster legality checks, decision horizon and static preseason-selected starting lineup outcome. Original 640 scenarios (4 perturbations per seat per season) use identical seed; 320 additional scenarios (2 per seat per season) use a new fixed seed. 960 scenarios and 4,800 focal-team drafts in total. All strategies share noise per scenario. 1,280 original ADP and market-only lineups and 11,008 pick identities replayed exactly. Outcome substitution invariance and roster checks passed. 673 / 960 scenarios had complete outcomes for all five strategies; missing outcomes were not zero-imputed. Both formats use archived 12-team PPR mock ADP, assumed starter slots and two bench slots; no kicker/DST, weekly lineup changes, injury replacements or waivers.

## Identical complete-case scenarios

Mean static starting-lineup season score edge against ADP:

| Strategy | 8 combined (266/384) | 12 standard (407/576) |
|---|---:|---:|
| Market scarcity | +31.36 | +10.42 |
| Early scarcity | +10.28 | -6.30 |
| Format hybrid | +13.85 | -6.30 |
| Starter scarcity | +24.95 | +20.06 |

Equal-year means versus ADP: market scarcity +21.62 (4/8 positive) and +3.09 (5/8); starter scarcity +16.78 (3/8) and +17.36 (5/8), respectively. Score advantage rates versus ADP: market scarcity 57.9% and 51.6%; starter scarcity 56.4% and 52.1%. This is not a fantasy league win rate.

## Direct comparison against market scarcity

| Strategy | 8 combined | 12 standard |
|---|---:|---:|
| Early scarcity | -21.08 | -16.72 |
| Format hybrid | -17.51 | -16.72 |
| Starter scarcity | -6.41 | +9.64 |

Starter scarcity vs market in original scenario panel: -4.88 (8), +10.90 (12). New-noise panel: -9.41 (8), +7.12 (12). Pairwise available-case sensitivity: -3.98 (8; n=318), +7.50 (12; n=477). Rules tied in 80.1% (8) and 65.4% (12) of common scenarios. The 12-team roster rule beat market in 19.4%, lost 15.2%, and tied 65.4%.

Season sensitivity: 12-team roster rule vs market equal-year mean +14.26, but only 4/8 positive years. 2019 mean +123.60; excluding that season as a post-hoc sensitivity gives equal-year mean -1.36 across other seven years. The new-noise panel's 12-team equal-year means vs ADP were negative for both market (-23.19) and starter scarcity (-8.14). Do not infer a reliable season-level edge from repeated seeds or from the aggregate gain.

## Research decision

Retain market scarcity as the main comparison baseline in the eight-team format; keep roster-adaptive scarcity as a candidate for twelve-team validation. Reject early-round and fixed round-band hybrid as a general improvement in these simulations. Do not optimize further against the same seasons solely to improve published numbers. Obtain genuinely new season or draft-room evidence, league-specific roster and market settings, address unresolved outcomes, and test weekly starter and injury/waiver management. In-season waiver breakout detection is a distinct prospective ranking and lead-time task, not a season-total draft study.

## Reproduction

- research/fi_draft_adaptive.py, commit 874dd65d6ebe437556359a7e455fe13211c43a99
- .github/workflows/fi-draft-adaptive.yml, commit 1af2ab3740fed59c88e914fe45577089171a6fee
- Successful workflow: https://github.com/Lenardjr/NFL-Edge-/actions/runs/49862790727
- Durable aggregate: data/fi_draft_research/adaptive-run-49862790727-1.json
- The workflow artifact includes lineup/pick outputs and per-policy usage.
