# FI-PRODUCT-003 — Player scouting, age, depth chart and opportunity ledger

Status: historical display prototype; no new recommendations, no production deployment. User requirement: age and depth chart for every draft player and complete scouting profile.

**Preseason cutoff**: 2025-08-25 00:00 UTC, start of archived 12-team PPR ADP window. Latest strictly prior per-team depth snapshot: 2025-08-24 07:14:21 UTC for all 32 teams. Source: pinned baseline 49807230055 (artifact 17003184561), expanded 49856068945 (17027615967), backfield 50849960133 (17458334433). Verify source receipts, ADP identity/price reconciliation, and dated snapshot; changing post-cutoff depth names cannot change selected archive. No 2025 season scoring is read. Historical weekly statistics use W1–17 of 2022–24, documented records, not zero imputation. Full manifest with data SHA-256 in [manifest](../data/fi_player_scouting/manifest.json).

## Coverage
- 2,950 unique profiles; 3,214 depth-chart entries, 2,949 listed identities, all 32 teams, all formations/positions in source including IDP, kicker and offensive line.
- 2,817 ages (95.5%); 133 missing DOB/biography, explicitly unknown. All **206/206** ADP board players have age; **205/206** dated depth match. One ADP-only player (Amari Cooper) has age and unknown team/chart. Six unresolved historical ADP identities matched on unique suffix-preserving exact normalized name + compatible position in dated chart, display only; original forecast identities/projections never changed.
- 695 depth-chart QB/RB/WR/TE profiles not in ADP cohort (not proof undrafted); 2,744 non-ADP profiles counting all positions. No automatic claim/draft scoring.
- GSIS then unique ESPN master crosswalk; conflicting GSIS/ESPN mappings fail closed. One conflicting team identity is flagged, never assumed retained/departed. Provider chart slot and positional rank preserved verbatim; particularly WR chart ordering must not be interpreted as guaranteed usage.
- Age measured at cutoff using DOB. Years since rookie season is elapsed seasons, not verified accrued NFL service. Draft capital, college, listed height/weight from archive master, with no claim height/weight dated to 2025. Missing draft data is unknown, not proof undrafted.
- 4,405 matched historical profile-seasons. QB/rushing/receiving opportunities, yards, TDs, PPR and 30/40 game counts where documented. IDP/K/OL/DST fantasy scoring not modeled; depth includes IDP and specialists.
- 128 team-position opportunity rooms (QB/RB+FB/WR/TE). Prior 2024 W1–17 attempts+carries+targets by team/position split into observed same team, documented elsewhere in dated snapshot and unresolved; no unrecorded player is treated as departed. League documented departing volume equals incoming prior volume. Changes are descriptive, not forecast opportunity.

Examples: historical Chuba Hubbard age 26 CAR RB rank 1 and Chase Brown age 25 CIN RB rank 1; age at 2025 cutoff is not present-day age. No 2026 or 2027 player ranking.

The Draft Desk now shows age, draft capital and same-team position depth in player comparisons, with a full profile action. The separate Player Scouting page searches all profiles, displays exact chart slots/ranks, bio, prior scoring and team-room context. Bundle is compressed, decompressed entry bytes verified against checksummed manifest. No new weights, no current roster lookup, no predictive superiority asserted.

Future product requirements: authoritative refreshed team roster, dated depth charts, injury/status and news with cutoff, contract/transaction context, snap/route/target participation, offensive line and coaching environment, schedule, college/rookie evidence, scoring/IDP/DST and league-specific replacement value. Separate dated facts from projections and unknowns. Commercial launch requires verified data access, licensing and independent forward testing; not covered here.
