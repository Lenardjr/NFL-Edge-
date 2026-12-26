# Corporation Fantasy Intelligence — product direction (working name)

This is a product direction for the existing Fantasy Intelligence research branch, not a claim that the research currently delivers a proven advantage.

## Customer promise
Help a fantasy manager make defensible decisions before and during a season: explain the modeled expectation, uncertainty, cost, alternatives, and what could make the decision wrong. Never guarantee wins or savings. Display the evidence timing and model version.

## Intended product surfaces
- Draft IQ: league-aware draft board, opportunity and replacement value, player comparisons, price sensitivity, next-pick availability.
- Waiver Wire: opportunity changes, role growth, high-upside adds and replacement value; timestamp signals before outcomes.
- Game Day: roster-specific weekly decision support; confirmed availability and uncertainty separated.
- Trade Desk: league-specific roster and replacement impact, trade comparisons, uncertainty.
- Research/track record: point-in-time predictions, baselines, resolved outcomes, sample sizes, calibration and missed calls. Keep the public track record honest.

## Draft IQ feature — Scare Factor (weekly game-breaking upside)
User objective: identify players whose weekly ceiling makes an opponent nervous, including inexpensive emerging players, rather than only ranking established stars by season totals.
- Estimate weekly PPR scoring distributions, 20/25/30/40+ point game probabilities, expected boom weeks, floor and low-score frequency, and a high-percentile ceiling (e.g., p90). Separate probability conditional on participation from unconditional weekly value, with missed games/uncertain status handled explicitly.
- Normalize relative to position and league scoring/settings; raw 30/40 PPR thresholds are illustrative for full PPR, not universal. Distinguish reliable elite ceiling from rare boom-or-bust volatility.
- Test predictors known before the draft: prior weekly ceilings and frequency, touch/target share, red-zone opportunities, explosive plays, role and usage trend, team offense, QB/coordinator/competition change when provenance supports it. Include uncertainty for rookies and players with small samples.
- Compare ceiling expectation against acquisition cost (ADP/auction dollars) and position/league replacement value. Flag affordable potential matchup-winners, not just expensive elite players. Keep highest-ceiling tier separate from best ceiling-per-cost tier.
- Validate using walk-forward historical weekly outcomes and later frozen prospective predictions. Compare against prior-year boom rates and ADP/position benchmarks; assess calibration, expected vs observed boom counts and price-matched lift. Do not equate one past 40-point week with repeatable upside.
- Eventually assess incremental matchup win impact given the actual roster, opposing lineup and scoring settings, retaining floor, availability and correlation of player outcomes. Do not claim actual win probability until independently validated.
- Display evidence and uncertainty; use watchlist tags until validated. This is a planned research/product capability, not a deployed score.

## Delivery stages
1. Research and reproducibility: preserve verified inputs, training cutoffs, tests, and versioned evidence. Established baselines remain the default where experimental policies fail.
2. Frozen prospective validation: choose primary criteria and eligible populations in advance; log every prediction before deadlines, including abstentions. Evaluate one truly unseen completed season and ongoing weekly replay where available. No retuning on the holdout.
3. Draft/season beta: support real league settings and imports with consent; compare decisions against real pick availability and roster context. Show no unsupported percentage or claim. User feedback tests whether explanations and workflows help.
4. Paid analytics readiness: review data-provider terms and commercial redistribution rights, privacy and security, brand/trademark availability, account/billing support, and documented customer communication. These have not yet been assessed. Do not use unlicensed league or team marks in merchandise.
5. Customer launch: only once the specific advertised functionality and accuracy claims are supported. Membership and merchandise are possible product lines, not revenue assumptions.

## Evidence gates
- All model inputs must predate the decision, with verifiable provenance.
- Compare against simple ADP-derived and other appropriate available baselines. Measure prediction calibration, price-matched player value, and actual roster/pick outcomes separately.
- Avoid treating repeated player-pair/draft-simulation rows as independent seasons. Report missing data.
- Define risk/uncertainty by observable outcomes, not medical diagnoses or promises.
- If an experimental model underperforms, keep it research-only; a useful watchlist is not necessarily a good draft override policy.

## Current state
FI-DRAFT-013 workload allocation and FI-DRAFT-014 probabilistic draft value are development experiments on reused seasons. Neither is promoted to production. The near-term focus is a reliable value watchlist and evidence-based comparison workflow before customer-facing draft recommendations.
Production stays unchanged.
