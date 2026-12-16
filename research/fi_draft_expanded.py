"""FI-DRAFT-003: expand dated 12-team PPR draft replay to 2016–2025.

Reuses FI-DRAFT-001 frozen inputs. Adds six archived ADP windows and corresponding
older player statistics. Normalize 16-game era totals to 17-game equivalents;
do not treat missing scoring rows as zero. Retrospective development experiment.
"""
import hashlib
import json
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pandas as pd
import fi_draft_baseline as base
import fi_draft_features as feat

SOURCE=Path("fi_draft_research")
OUT=Path("fi_draft_expanded")
OLDER=OUT/"raw_older"
YEARS=range(2016,2026)

def weeks(y):return 17 if y<=2020 else 18
def scale(y):return 17/16 if y<=2020 else 1.

def completed_schedule(schedule,y):
    g=schedule[schedule.season.eq(y)&schedule.game_type.eq("REG")]
    total_games=256 if y<=2020 else 272
    if len(g)<total_games-1 or g.home_score.notna().sum()<total_games-1 or g.away_score.notna().sum()<total_games-1:
        raise ValueError(f"Season schedule incomplete {y}")
    start=pd.to_datetime(g.gameday).min()
    end=pd.to_datetime(g.gameday).max()
    if pd.isna(start) or pd.isna(end) or end>=pd.Timestamp(datetime.now(timezone.utc).date()):
        raise ValueError("Season not completed")
    return start

def weekly_rows(raw,y):
    if set(raw.season.dropna().unique())!={y}:raise ValueError("Mixed seasons")
    z=raw[raw.season_type.eq("REG")&raw.week.between(1,weeks(y))&raw.player_id.notna()].copy()
    if z.empty or z.week.nunique()!=weeks(y) or z.duplicated(["player_id","week"]).any():
        raise ValueError(f"Incomplete/duplicate weekly data {y}")
    for c in feat.RAW:
        z[c]=pd.to_numeric(z[c],errors="coerce")
        if not np.isfinite(z[c]).all():raise ValueError(f"Missing/nonfinite {c} in {y}")
    if z[["attempts","carries","targets","passing_tds","rushing_tds","receiving_tds"]].lt(0).any().any():
        raise ValueError("Negative count")
    return z

def actuals(raw,y):
    z=weekly_rows(raw,y)
    out=z.groupby("player_id").agg(points_raw=("fantasy_points_ppr","sum"),recorded_weeks=("week","nunique")).reset_index().rename(columns={"player_id":"pid"})
    out["points"]=out.points_raw*scale(y)
    return out

def era_features(raw,y):
    if y>=2021:return feat.prior_features(raw,y)
    z=weekly_rows(raw,y)
    z["opp"]=z.attempts+z.carries+z.targets
    z["td_ppr"]=4*z.passing_tds+6*(z.rushing_tds+z.receiving_tds)
    z["non_td_ppr"]=z.fantasy_points_ppr-z.td_ppr
    cutoff=weeks(y)-6
    def summary(g):
        n=len(g);opp=g.opp.sum()
        early=g[g.week.le(cutoff)];late=g[g.week.gt(cutoff)]
        comparable=len(early)>=2 and len(late)>=2
        return pd.Series(dict(prior_recorded_weeks=n*scale(y),prior_opp=opp*scale(y),prior_opp_per_record=opp/n,
            prior_non_td_ppr_per_opp=g.non_td_ppr.sum()/opp if opp>=15 else np.nan,
            prior_td_ppr_per_opp=g.td_ppr.sum()/opp if opp>=15 else np.nan,
            late_opp_change=late.opp.mean()-early.opp.mean() if comparable else np.nan,
            late_ppr_change=late.fantasy_points_ppr.mean()-early.fantasy_points_ppr.mean() if comparable else np.nan,
            late_record_fraction=len(late)/6,prior_total_check=g.fantasy_points_ppr.sum()*scale(y)))
    f=z.groupby("player_id",sort=False).apply(summary,include_groups=False).reset_index().rename(columns={"player_id":"pid"})
    f["feature_season"]=y;f["season"]=y+1
    return f

def collect():
    original=feat.verify_inputs(SOURCE)
    receipts={}
    def get(name,url):
        p=OLDER/name
        receipts[name]=base.download(url,p)
        return p
    schedule=pd.read_csv(SOURCE/"schedule.csv",low_memory=False)
    master=pd.read_csv(SOURCE/"master.csv",low_memory=False)
    index=base.identity(master)
    outcomes={};features=[]
    for y in range(2015,2026):
        p=SOURCE/f"weekly_{y}.csv" if y>=2021 else get(f"weekly_{y}.csv",base.URL+f"stats_player/stats_player_week_{y}.csv")
        raw=pd.read_csv(p,low_memory=False)
        outcomes[y]=actuals(raw,y)
        if y<2025:features.append(era_features(raw,y))
        print("STATS",y,len(outcomes[y]),flush=True)
    frames=[];coverage=[]
    for y in YEARS:
        first=completed_schedule(schedule,y)
        p=SOURCE/f"adp_{y}.json" if y>=2022 else get(f"adp_{y}.json",f"https://fantasyfootballcalculator.com/api/v1/adp/ppr?position=all&teams=12&year={y}")
        z,a=base.parse_adp(json.loads(p.read_bytes()),y,first,index)
        z=z.merge(outcomes[y].rename(columns={"points":"actual","points_raw":"actual_raw"}),on="pid",how="left",validate="many_to_one")
        z=z.merge(outcomes[y-1].rename(columns={"points":"previous_points","points_raw":"previous_points_raw","recorded_weeks":"previous_recorded_weeks"}),on="pid",how="left",validate="many_to_one")
        a.update(recorded_outcomes=int(z.actual.notna().sum()),missing_outcomes=int(z.pid.notna().sum()-z.actual.notna().sum()),
                 prior_and_target_recorded=int((z.previous_points.notna()&z.actual.notna()).sum()),
                 target_games=weeks(y)-1,season_scale=scale(y))
        if a["recorded_outcomes"]<50:raise ValueError("Insufficient matched outcomes")
        coverage.append(a);frames.append(z)
        print("EXPANDED_COVERAGE",json.dumps(base.clean(a)),flush=True)
    z=pd.concat(frames,ignore_index=True).merge(pd.concat(features,ignore_index=True),on=["season","pid"],how="left",validate="many_to_one")
    valid=z.previous_points.notna()
    if not z.loc[valid,"feature_season"].eq(z.loc[valid,"season"]-1).all():raise ValueError("Feature date violation")
    if not z.prior_total_check.notna().eq(valid).all() or not np.allclose(z.loc[valid,"prior_total_check"],z.loc[valid,"previous_points"],atol=1e-6):raise ValueError("Prior coverage/totals mismatch")
    # Require identical recent cohort and features against original inputs.
    recent=z[z.season.ge(2022)].reset_index(drop=True)
    old=feat.join_features(SOURCE).reset_index(drop=True)
    keys=["season","player_id","pid","position","adp","position_rank","actual","previous_points",*feat.VOLUME,*feat.EFF,*feat.TREND]
    pd.testing.assert_frame_equal(recent[keys],old[keys],check_exact=False,check_dtype=False,rtol=1e-9,atol=1e-9)
    return z,coverage,receipts,original

def summary(pred):
    m=feat.score(pred)
    return [r for r in m if r["cohort"]=="recorded"]

def main():
    OUT.mkdir(exist_ok=True);OLDER.mkdir(exist_ok=True)
    z,coverage,receipts,original=collect()
    # Recent matched test cohorts only; short training and expanded training are directly paired.
    short=z[z.season.ge(2022)].copy()
    recent_years=(2023,2024,2025)
    short_pred=pd.concat([feat.forecast(short,y) for y in recent_years],ignore_index=True)
    expanded_pred=pd.concat([feat.forecast(z,y) for y in recent_years],ignore_index=True)
    earlier_pred=pd.concat([feat.forecast(z,y) for y in range(2018,2023)],ignore_index=True)
    pd.testing.assert_frame_equal(short_pred[["season","player_id","pid","actual"]],expanded_pred[["season","player_id","pid","actual"]])
    short_scores=summary(short_pred)
    short_all={r["model"]:r for r in short_scores if r["season"]=="ALL" and r["position"]=="ALL"}
    if short_all["market"]["n"]!=original["aggregate"]["n"] or not np.isclose(short_all["market"]["mae"],original["aggregate"]["market_mae"],atol=1e-8) or not np.isclose(short_all["blend"]["mae"],original["aggregate"]["blend_mae"],atol=1e-8):
        raise ValueError("Original benchmark comparison failed")
    # Outcome invariance for expanded-training forecast, evaluation-year only.
    for y in recent_years:
        modified=z.copy();modified.loc[modified.season.eq(y),"actual"]=9999.
        p=feat.forecast(modified,y).reset_index(drop=True)
        q=expanded_pred[expanded_pred.season.eq(y)].reset_index(drop=True)
        if not np.allclose(p[feat.MODEL_NAMES],q[feat.MODEL_NAMES]):raise ValueError("Outcome leakage")
    summary_data=base.clean(dict(experiment="FI-DRAFT-003",status="EXPLORATORY_DEVELOPMENT_REPLAY",
        original_run=49807230055,source_attribution="Fantasy Football Calculator — https://fantasyfootballcalculator.com",
        previous_sources_verified=len(original["receipts"]),new_receipts=receipts,coverage=coverage,
        recent_cohort_equal=True,outcome_invariance_passed=True,short_training=short_scores,
        expanded_training_recent=summary(expanded_pred),expanded_training_earlier=summary(earlier_pred),
        targets_short=feat.targets(short_pred),targets_expanded=feat.targets(expanded_pred),
        limitations=["16-game-era totals, cumulative opportunity, and recorded-week counts multiplied by 17/16; not a claim of actual points or confirmed games played.",
          "Per-record/efficiency rates unchanged, earlier late-window defined as final six calendar weeks of 17-week regular season.",
          "Archived ADP dates validated strictly before opening day; provider archive retrieved retrospectively; current team labels excluded.",
          "Earlier 2018–22 walk-forward is additional retrospective evidence, not a frozen prospective holdout. Recent 2023–25 reused development years.",
          "Earlier seasons, especially 2020, differ from current NFL and ADP environment; normalization is a simplistic exposure adjustment.",
          "Matched recorded outcomes only, no missing outcome zero imputation. No expert projection or league-specific benchmark.",
          "No changes to feature model weights, regularization or candidate selection relative to FI-DRAFT-002."]))
    for label,pred in [("short_recent",short_pred),("expanded_recent",expanded_pred),("expanded_earlier",earlier_pred)]:
        pred.to_csv(OUT/f"{label}.csv",index=False)
    z.to_csv(OUT/"expanded_join.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(summary_data,indent=2,allow_nan=False))
    for k in ("short_training","expanded_training_recent","expanded_training_earlier"):
        print("EXPANDED_RESULT",k,json.dumps([r for r in summary_data[k] if r["season"]=="ALL" and r["position"]=="ALL"]),flush=True)

if __name__=="__main__":main()
