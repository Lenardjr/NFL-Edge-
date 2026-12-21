# FI-DRAFT-007: Round two RB now versus wait

Status: **exploratory, not promoted**. Research branch only; Draft Desk v0.1 and Game Engine unchanged.

## Protocol

- Verified FI-DRAFT-003/004 role archive (run 49859236730) and original/expanded ADP receipts. Eight reused outcome seasons (2018–25). 
- 320 paired simulated rooms (two independent perturbed ADP boards per seat, both formats, fixed new seed 20261221). First round and all rounds after round two use the existing greedy 75/25 blend roster-utility strategy.
- Round two restricts all three strategies to legal RBs inside the existing two-league-round ADP candidate window; compare earliest ADP, immediate roster value (including 2% reserve surplus), and two-pick mean projected padded starter utility plus the same reserve bonuses for both picks.
- For every current RB option in each state, simulate 24 independently resampled opponent boards with exact roster legality; use the same draws across options, then choose the next legal greedy selection. No actual opponent noise or target outcomes are passed to this decision policy. Only report realized synthetic next-pick availability after freezing the selection. 
- Evaluate completed focal teams with identical preseason blend-selected starters and recorded season PPR totals. No missing outcomes zero-imputed. Replays of prior greedy selections and target-outcome mutations passed.
- Independent draw rankings do not condition on the order of already-selected players beyond the known board. 24 draws are noisy. Availability rows are correlated and use the same synthetic ADP mechanism, not real-league calibration.

## Result

| Format | States | Common complete | Changed vs greedy | Mean starting season PPR difference vs greedy | vs earliest ADP |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 combined | 128 | 118 | 8 | -7.893 | -8.667 |
| 12 standard | 192 | 177 | 1 | +0.370 | -4.238 |

All nine changed picks were in 2023. In the eight-team format, all eight changed from Josh Jacobs to Nick Chubb, and all lost on complete starter outcomes; mean difference -116.425 among changed states. The one 12-team change was Josh Jacobs to Derrick Henry (+65.56). Not nine independent outcomes. Split-half winner agreement 98.44% and 100% respectively.

2,560 current option rows and 18,866 counterfactual availability rows. In the simulated 8-team high-survival band (>75%), average prediction 95.89%, observed synthetic survival 95.03%; 12-team 95.64% vs 95.30%. Midrange forecasts substantially less certain; this is simulator consistency only, not evidence that a real player has a calibrated probability of remaining available.

## Manually expanded example (not counted in main study)

2025 archived 8-team PPR board, seat 6, first ten skill picks use earliest legal ADP; Jahmyr Gibbs rostered, on clock at pick 11, next pick 22. Both Chase Brown and Chuba Hubbard legal, but Hubbard outside the policy's candidate window. Deliberately include both for illustration (not policy optimization). Use 24 draws with SeedSequence([20261221,2025,8,5,0,2]), same blend and replacement levels as research. 
- Brown ADP 20.1 / blend 224.66; choose him now: Hubbard still unselected in 24/24 draws. Modal next selection Lamar Jackson (18/24).
- Hubbard ADP 40.2 / blend 201.98; choose him now: Brown still unselected in 11/24 draws. Modal next selection Lamar Jackson (20/24).
- Brown-first mean padded two-pick roster utility 1445.94, Hubbard-first 1423.98 (difference 21.96). Utility includes virtual replacement starters, not predicted actual final team points.
- Historical reconstructed inputs, not contemporaneously issued predictions, not 2027 rankings, not real-league odds or hindsight outcome optimization. 

## Decision

No automatic two-pick override. Retain next-pick scenarios as an explanatory research feature only. Need stronger player-level forecasts and honest calibration against independent pre-draft snapshots before promotion. Same-position rank disagreement and tail-risk (upside/availability) are more relevant than optimizing a weak forecast. Existing role/efficiency/momentum evidence must be contrasted on fair same-position head-to-head cases, using prior-only training data.

## Evidence

- Successful Actions run: https://github.com/Lenardjr/NFL-Edge-/actions/runs/50840573929
- Artifact ID 17455571118: lineups.csv, options.csv, availability.csv, summary.json.
- CI aggregate: `data/fi_draft_research/wait-run-50840573929-1.json`.
- No production release, no endorsement of strategy superiority. Actual season outcomes reused; ADP from 12-team mocks applied to both formats; no weekly substitutions, waiver claims, injury replacement or real fantasy wins.
