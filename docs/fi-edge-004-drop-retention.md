# FI-EDGE-004 — Drop risk and roster retention

**Research only.** No universal retention rule earned promotion. Keep prior
format-specific challengers frozen; use retention risk as explanatory research
context, not an automatic veto. Next prioritize outcome coverage and uncertainty
before adding more weights.

## Design and evidence
Prior frozen FI-EDGE-003 run 52444067491 artifact 18113075549. Reproduced exactly
2,000 control focal roster-weeks and 20,800 control claim rows (submitted bids,
adds/drops, priority fulfillment), and 2,000 paired contrast rows. Source
FI-EDGE-001 scores artifact 18110837588, draft inputs baseline/expanded/role runs
49807230055 / 49856068945 / 49859236730, manifest verification unchanged.
Identical 100 synthetic initial rooms (8-team combined WR/TE or 12-team standard
PPR), two bench slots, seeded ADP dispersion, W3–4 common warmup, competing
persistent ownership, W5–12 transactions / W5–14 lineups, common forecasts,
shared candidate shortlists and one acquisition per manager per week. All
opponents still use recent-value utility; only focal policy differs. No actual
league ownership, trades, FAAB, current injury/roster/depth-chart reports, or
later-week data available to managers. No claim cutoffs skipped. Same
Wednesday cutoff, completed games only, common first-kickoff lineup.
5,000 focal roster-weeks, 12,000 paired rows (two outcome tiers; six contrasts),
52,000 claim rows (including opponents/no-claim), 2,234 successful focal moves
across five policies and rooms, not unique players or real-world transactions.

## Retention prediction
2018–25: 32,237 player-week observations; 2021–25: 20,349 evaluated with
logistic model fitted strictly on earlier seasons. Include preseason-listed
mapped players (even if no current-season record) and players actually
observed before the decision. No target-week player universe.
Features: position, preseason ADP/prior and missingness, existing forecasts,
recent recorded PPR, high/low, recorded counts and last gap, weighted recent
and prior usage, known schedule proxy (not availability), prior-minus-recent
forecast. Score at W5–12 cutoffs. Mutation of 2025 W8+ scoring and carries
left decision features through W8 unchanged. Exclude unmapped ADP identities
from training; use explicit unknown penalty in replay.

Target: two documented starter-level games in W/W+1/W+2 (QB >=18, RB/WR >=12,
TE >=10 PPR); simple investigator-selected thresholds, not true league
replacement value. Missing scoring not called injury or performance zero.
Label documents positives only; unresolved reported separately and resolved-only
metric retained. Probability measures documented outcome, not actual return to
health or complete latent player productivity.

| Period | Evaluated | Documented | Unresolved | Model Brier | Position-rate Brier |
|---|---:|---:|---:|---:|---:|
| 2021–24 | 16,208 | 1,938 | 7,156 | .07424 | .10505 |
| 2025 | 4,141 | 457 | 1,783 | .07096 | .09840 |

Position-rate benchmark is deliberately simple, not a strong commercial
forecast. Model scores improve this benchmark but are not evidence of
transaction utility; 2025 is a reused historical season. 2025 model AP .508 vs
position-rate .120; 2025 resolved-only model Brier .10946. High unresolved
coverage and repeat player-weeks limit inference. Metrics by season and subset
in archived summary.

## Fixed safeguards
Keep both FI-EDGE-003 controls (recent_value and opportunity_value) for exact
parity. Choose primary reference by format following prior experiment:
8-team opportunity, 12-team recent (post-prior-results choice, not untouched
replication). For every possible legal drop/add, add extra cost before the
existing projected utility hurdle; opponents unchanged. No hard star veto.
- Flat: .75 additional cost for every drop.
- Anchor: prior 005 recovery-only component .5*max(0,preseason_base-recent_base)
  *3/(3+recorded_games), avoid double-counting the existing reversal fee.
- Learned: 2*estimated documented two-starter-game probability; missing score
  .75. Penalty in modeled gain units, not a literal expected point loss.
All are investigator-defined fixed choices, not fitted to replay results.

## Primary results
Average incremental recorded PPR points per **common resolved focal lineup
week**, relative to the format-specific control (both comparisons and all
policy contrasts resolvable). Do not extrapolate to full-season or wins.

| Format/period | Common/attempted | Flat | Anchor | Learned |
|---|---:|---:|---:|---:|
| 8 combined 2021–24 | 224/320 | -.582 | -1.568 | -.533 |
| 8 combined 2025 | 41/80 | +1.024 | -2.200 | +.488 |
| 12 standard 2021–24 | 270/480 | +.062 | +.037 | -.079 |
| 12 standard 2025 | 64/120 | -.387 | -.842 | -.124 |

Pair-specific coverage (all resolvable pairs, not common, different denominators):
8-team learned older -.327/296 of 320; 2025 +.656/68 of 80;
flat older -.384/293, 2025 +.791/74. 12-team learned older +.075/434 of 480,
2025 -.216/108 of 120; flat older -.132/396, 2025 -.456/99. Pair-specific and
common results disagree on sign of a tiny older 12-team learned change,
underlining the coverage issue. Inferred bye sensitivity identical to these
primary common estimates. 2025 learned 8-team only six fully resolvable
10-week paired rooms (+3.18 mean total there); flat also six (-4.35 mean total),
different selected subsets, not reliable extrapolation. No evidence of general
improvement. 8-team learned older year effects +.159,-.809,-.292,-.356; 12-team
-.374,+.302,+.712,-.270, then 2025 -.216. No uncertainty claim based on
independent seats; shared seasons/games cause dependency.

## Did the safeguards prevent harmful drops?
2025 8-team opportunity control 42 transactions; flat 35; learned 38; anchor
39 (64 decision opportunities each). Dropped players started for opponents
within next three weeks in 5,3,3,6 transactions respectively, with known
opponent starter points 65.34,27.84,30.94,80.10 (not causal, not unique,
and incomplete). Four documented subsequent two-start-level-game drops in
opportunity, one flat, four learned, three anchor; unresolved 29/42,28/35,
27/38,27/39. Fewer dropped-player opponent starts can simply reflect fewer moves.
Do not equate retained stock or foregone claim with a net benefit. 12-team
recent control 50 transactions; flat 40, learned 47, anchor 41 (96 opportunities);
nine opponent-started-drop transactions for control, six flat, nine learned,
eight anchor.

### Illustrative 2025 decisions, post-run
8-team seat 5 W12 (same focal roster previous week): opportunity control
acquired George Kittle and dropped Chris Olave, projected gain 1.293 after
standard costs. Learned estimated Olave documented useful future scoring at
39.9%, thus an additional .798 gain-unit retention cost; learned made no move
(as did flat and anchor). Olave recorded 16.0,14.7,6.0 PPR, Kittle 13.8,10.7,
missing. Observed learned vs opportunity selected-lineup deltas +2.2,+4.0,-4.2
in W12–14, net +2.0 in this scenario. Do not claim all individual raw points
would have been started; shared starters cancel and empty slots differ.
Counterexample 8-team seat 4 W8: opportunity added DeVonta Smith, dropped
Xavier Worthy, projected gain 1.166; learned held, prior probability for
Worthy 17.4%, additional cost .348. Selected-lineup deltas -4.1,0,-24.04
W8–10 (-28.14) as the policy worlds evolved. Thus a veto-like effect can
prevent genuine improvements; one anecdote is not independent validation.

## Next
Retention score as explanatory evidence only, maintain previous controls.
Before testing further weights, audit recorded missing outcomes against
receipt-verified roster/snap/team-continuity evidence, separating observed
non-participation, inferred bye, ambiguous identity/club, and unresolved records.
Keep original decisions frozen; measure increase in outcome coverage and
whether prior comparisons survive stricter evaluation. Prospective 2026/27
timestamped injury/depth/league ownership capture will be needed for
live-product verification. Website unchanged.
