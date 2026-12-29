# FI-EDGE-002 — Identifying the next beneficiary of a receding role

**Decision: retain role model as research challenger; do not promote extra transfer
features.** Keep the evidence for player scouting and prospective recording.
No changes to live rankings or product prototype.

## Design
Source: FI-EDGE-001 run 52441619264 artifact 18110837588; baseline weekly archives
runs 49807230055 and 49856068945, verified by receipts. Same fixed emerging
candidate pool, labels and Wednesday cutoff. 11,651 player-week rows (2018–25),
7,452 scored (2021–25), 1,567 in 2025. Each test season fits exclusively earlier
seasons, including imputation. Compare exact frozen role (baseline probability
parity within 1e-6), market+recent, and prespecified role-plus-transfer.
2025 is a chronological replication, not an untouched holdout. All feature and
threshold choices here are investigator-defined; this was not preregistered in an
independent registry. The target is two documented starter-level PPR games of
the next three (12 RB/WR, 10 TE), not actual league replacement. Same three alerts
per position/week and three-week cooldown, no ADP slice diagnostic (not actual
free ownership). Missing outcomes potentially changing target classification
remain unresolved; primary labels count only documented positives.

For last observed team and position, use last four *completed scheduled team
games* before cutoff (bye-safe); require two observed records to establish the
highest-volume same-position teammate excluding the candidate. Weighted
opportunity = .65*carries+1.5*targets, not literal touches. Established threshold
8/game; compare prior two vs most recent two. Observed vacancy: at least 40%
and 3 weighted-opportunity decline, with two recent records; separately identify
missing teammate scoring records and actual recorded other-team moves.
Never translate absent data to zero workload or presume an injury. Candidate
gain and share changes require all four same-team observations. Include
competition count, room total recorded workload change, captured fraction when
measurable; no injury, next-week production, current ownership or later chart in
model. All source weeks precede decision; future mutation passed across years.
Team totals represent recorded opportunities, not missing team/participation data.

## Results
| Model | 2021–24 hits/288 | 2025 hits/72 | 2025 strict early | 2025 Brier | 2025 AP |
|---|---:|---:|---:|---:|---:|
| Market + recent | 114 | 29 | 5 | .05801 | .35639 |
| Role | 116 | 29 | 6 | .05715 | .36498 |
| Role + transfer | 110 | 28 | 7 | .05724 | .36312 |

2021–24 role+transfer minus role Brier +.000292 (95% paired player-season
cluster bootstrap interval -.000147 to +.000724); 2025 +.000097
[-.000663,+.000846]. Lower better. Both inconclusive and point estimates worse.
No ADP 2021–24 market 29, role 28, transfer 26 of 288; 2025 market 10,
role 11, transfer 10 of 72. Transfer's marginal no-ADP probability improvement
2025 (Brier .03067 vs .03074) does not establish shortlist improvement; paired
interval [-.000322,+.000177]. Strict early means documented first target week
below threshold then both later weeks above. No proof of incremental actionable
edge. No blanket promotion even if one season/slice improves.

| Teammate situation | 2021–24 documented | 2025 documented |
|---|---:|---:|
| Observed decline, no measured +3 candidate gain | 37/490 | 6/140 |
| Observed decline + candidate gain | 3/29 | 0/4 |
| Missing peer record, no recorded move | 27/506 | 14/162 |
| Stable/other | 175/3157 | 44/841 |
| No established peer | 185/1685 | 55/418 |
| Recorded other-team move | 1/18 | 0/2 |

Descriptive, confounded groups; denominators contain uncertain outcomes. No
causal inference. For example, after the Week 10 2025 decision, Tyrone Tracy Jr.
(8.1,17.9,16.0) and Michael Wilson (7.4,33.5,21.8) qualify as genuinely early
documented outcomes after a peer missing a scoring record. These are examples
from the candidate pool, not proof that they were free agents or newly caught
by the challenger. One actual transfer-only shortlist miss was Aaron Jones
(Week 10, Jordan Mason recorded decline 6.05 weighted opportunities,
then 15.9,11.1,8.7). Transfer-only Harold Fannin Jr. W12 was a strict early hit
(8.4,11.3,25.4) but had no established peer, so not a vacancy success.

## Independent 2025 RB chart coverage diagnostic
Use receipt-verified archived timestamped depth charts (backfield run
50849960133 artifact 17458334433), RB in 3WR 1TE formation only; latest
team chart strictly before each of two weekly decision cutoffs, maximum age
seven days, GSIS matched and nonconflicting rank required. Capture timestamps
do not independently prove contemporaneous publication. Older chart archives
not timestamp-qualified. Not a fitted feature and not selected as a policy.
451 observations; 410 matched both ranks. Candidate rank improved 22 times,
2 documented hits (1 unresolved); unchanged/worse 388, 41 hits (68 unresolved).
357 four-rank matches (candidate and peer both cuts); six candidate-up/peer-down
cases, one documented hit, one unresolved. Very small sample.
RJ Harvey Week 12: chart RB2 to RB1, J.K. Dobbins RB1 to RB4; archived subsequent
weeks 12–14: missing scoring record, 21.2, 22.0. Neither role nor transfer
shortlist selected Harvey at that decision. This is a useful specific failure
to track prospectively, not proof of a breakout-ranking advantage. Tyrone Tracy
Week 9 also moved RB2 to RB1 (Skattebo RB1 to RB4) but did not meet the three-week
sustained target at that cutoff. Avoid automatic upgrades based merely on rank.

## Next
Keep the prior role challenger and market comparator frozen. Replay synthetic
ownership from draft through weekly acquisitions with identical claim and
drop rules, active-lineup constraints, and no target-week leakage. Measure
actual *incremental usable starter points* and opportunity cost versus existing
waiver policy, not just hit-rate. Timestamp live injury/depth/ownership data
prospectively, then validate context upgrades in a fresh period.
