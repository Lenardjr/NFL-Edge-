"""FI-DRAFT-002: prior-year usage, efficiency and momentum ablations.

Inputs are the original FI-DRAFT-001 artifact (no new provider calls).
Retrospective development evidence only: 2023–25 results were seen previously.
All training rows precede each evaluation season; no target-year stats as inputs.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from fi_draft_baseline import market_value, HISTORY_WEIGHT, clean, POS

ROOT=Path("fi_draft_research")
OUT=Path("fi_draft_features")
PENALTY=15.0
MAX_CORRECTION=120.0
BASE=["market","previous_points"]
VOLUME=["prior_recorded_weeks","prior_opp_per_record","prior_opp"]
EFF=["prior_non_td_ppr_per_opp","prior_td_ppr_per_opp"]
TREND=["late_opp_change","late_ppr_change","late_record_fraction"]
MODELS={
    "ridge_history":BASE,
    "ridge_volume":BASE+VOLUME,
    "ridge_efficiency":BASE+EFF,
    "ridge_momentum":BASE+TREND,
    "ridge_all":BASE+VOLUME+EFF+TREND,
}
MODEL_NAMES=["market","blend",*MODELS]
RAW=["attempts","carries","targets","passing_tds","rushing_tds","receiving_tds","fantasy_points_ppr"]

def verify_inputs(root):
    manifest=json.loads((root/"summary.json").read_text())
    if manifest["experiment"]!="FI-DRAFT-001":raise ValueError("Unexpected source")
    for key,receipt in manifest["receipts"].items():
        path=root/key
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=receipt["sha256"]:
            raise ValueError(f"Source digest mismatch: {key}")
    return manifest

def prior_features(raw,source_year):
    required={"season","season_type","week","player_id",*RAW}
    if not required.issubset(raw.columns):raise ValueError(f"Missing stats {required-set(raw.columns)}")
    # The caller supplies ONLY the prior season. Reject mixed-year files.
    if set(raw.season.dropna().unique())!={source_year}:raise ValueError("Cross-season input")
    z=raw[raw.season_type.eq("REG")&raw.week.between(1,18)&raw.player_id.notna()].copy()
    if z.empty or z.duplicated(["player_id","week"]).any() or z.week.nunique()!=18:raise ValueError("Invalid weekly rows")
    for c in RAW:
        z[c]=pd.to_numeric(z[c],errors="coerce")
        if not np.isfinite(z[c]).all():raise ValueError(f"Missing/nonfinite weekly stat: {c}")
    if z[["attempts","carries","targets","passing_tds","rushing_tds","receiving_tds"]].lt(0).any().any():raise ValueError("Negative count")
    z["opp"]=z.attempts+z.carries+z.targets
    z["td_ppr"]=4*z.passing_tds+6*(z.rushing_tds+z.receiving_tds)
    z["non_td_ppr"]=z.fantasy_points_ppr-z.td_ppr
    def summary(g):
        n=len(g);opp=g.opp.sum()
        early=g[g.week.le(12)];late=g[g.week.ge(13)]
        comparable=len(early)>=2 and len(late)>=2
        return pd.Series(dict(prior_recorded_weeks=n,prior_opp=opp,prior_opp_per_record=opp/n,
            prior_non_td_ppr_per_opp=g.non_td_ppr.sum()/opp if opp>=15 else np.nan,
            prior_td_ppr_per_opp=g.td_ppr.sum()/opp if opp>=15 else np.nan,
            late_opp_change=late.opp.mean()-early.opp.mean() if comparable else np.nan,
            late_ppr_change=late.fantasy_points_ppr.mean()-early.fantasy_points_ppr.mean() if comparable else np.nan,
            late_record_fraction=len(late)/6,prior_total_check=g.fantasy_points_ppr.sum()))
    features=z.groupby("player_id",sort=False).apply(summary,include_groups=False).reset_index().rename(columns={"player_id":"pid"})
    # Source/target identity explicit: no target-season data attached.
    features["feature_season"]=source_year
    features["season"]=source_year+1
    return features

def join_features(root):
    z=pd.read_csv(root/"joined_adp_outcomes.csv",low_memory=False)
    if set(z.season.unique())!={2022,2023,2024,2025}:raise ValueError("Unexpected ADP seasons")
    frames=[]
    for y in range(2021,2025):
        frames.append(prior_features(pd.read_csv(root/f"weekly_{y}.csv",low_memory=False),y))
    f=pd.concat(frames,ignore_index=True)
    z=z.merge(f,on=["season","pid"],how="left",validate="many_to_one")
    valid=z.previous_points.notna()
    if not z.loc[valid,"feature_season"].eq(z.loc[valid,"season"]-1).all():raise ValueError("Incorrect feature season")
    if not np.allclose(z.loc[valid,"prior_total_check"],z.loc[valid,"previous_points"],atol=1e-6):raise ValueError("Prior total mismatch")
    if not z.prior_total_check.notna().eq(valid).all():raise ValueError("Prior coverage mismatch")
    return z

def loo_market(train):
    # Cross-fit training market expectations by leaving out each row itself.
    # All labels used here predate the evaluated season.
    result=pd.Series(index=train.index,dtype=float)
    for _,g in train.groupby("position"):
        ranks=g.position_rank.to_numpy(float)
        w=np.exp(-np.abs(ranks[:,None]-ranks[None,:])/5.)
        np.fill_diagonal(w,0)
        if np.any(w.sum(axis=1)==0):raise ValueError("Insufficient train market support")
        result.loc[g.index]=(w@g.actual.to_numpy(float))/w.sum(axis=1)
    return result

def design(train,test,fields):
    a=train[fields].to_numpy(float);b=test[fields].to_numpy(float)
    xa=[];xb=[]
    # Fit imputation/scaling on train only, flag unavailable features.
    for j in range(a.shape[1]):
        av=a[:,j];bv=b[:,j];valid=np.isfinite(av)
        m=float(np.mean(av[valid])) if valid.any() else 0.
        sd=float(np.std(av[valid])) if valid.any() else 1.
        sd=max(sd,1e-6)
        xa.append(np.clip((np.where(valid,av,m)-m)/sd,-3,3))
        xb.append(np.clip((np.where(np.isfinite(bv),bv,m)-m)/sd,-3,3))
        xa.append((~valid).astype(float));xb.append((~np.isfinite(bv)).astype(float))
    return np.column_stack([np.ones(len(train)),*xa]),np.column_stack([np.ones(len(test)),*xb])

def fit_project(train,test,fields):
    # Position-specific ridge on residual vs cross-fitted historical market.
    # Intercept is also penalized so small pools shrink toward the market.
    xa,xb=design(train,test,fields)
    residual=(train.actual-train.market).to_numpy(float)
    coef=np.linalg.solve(xa.T@xa+PENALTY*np.eye(xa.shape[1]),xa.T@residual)
    adjustment=np.clip(xb@coef,-MAX_CORRECTION,MAX_CORRECTION)
    return np.maximum(0,test.market.to_numpy()+adjustment)

def forecast(z,y):
    train=z[z.season.lt(y)&z.actual.notna()].copy()
    test=z[z.season.eq(y)].copy()
    assert train.season.max()<y
    train["market"]=loo_market(train)
    test["market"]=[market_value(train,p,r) for p,r in zip(test.position,test.position_rank)]
    test["history_available"]=test.previous_points.notna()
    test["blend"]=np.where(test.history_available,(1-HISTORY_WEIGHT)*test.market+HISTORY_WEIGHT*test.previous_points,test.market)
    for model,fields in MODELS.items():
        test[model]=test.market
        for p in POS:
            t=train[train.position.eq(p)&train.previous_points.notna()]
            q=test[test.position.eq(p)&test.history_available]
            if len(t)<8:raise ValueError("Insufficient prior history training")
            if len(q):test.loc[q.index,model]=fit_project(t,q,fields)
    # Test outcomes were not referenced in forecast construction.
    return test

def score(test):
    rows=[]
    for (year,pos),g in [(("ALL","ALL"),test),*list(test.groupby(["season","position"])),
                       *[((y,"ALL"),g) for y,g in test.groupby("season")],
                       *[(("ALL",p),g) for p,g in test.groupby("position")]]:
        for cohort,h in [("recorded",g[g.actual.notna()]),("prior_available",g[g.actual.notna()&g.history_available])]:
            if h.empty:continue
            for model in MODEL_NAMES:
                e=h[model]-h.actual
                rows.append(dict(season=year,position=pos,cohort=cohort,model=model,n=len(h),
                    mae=float(e.abs().mean()),rmse=float(np.sqrt((e**2).mean())),bias=float(e.mean())))
    return rows

def targets(test):
    results=[]
    for y,g in test.groupby("season"):
        pool=g[g.history_available&g.pid.notna()].copy()
        for model in MODEL_NAMES[1:]:
            pool["surplus"]=pool[model]-pool.market
            pool["realized"]=pool.actual-pool.market
            q=pool.sort_values(["surplus","adp","pid"],ascending=[False,True,True])
            for group,h in [("top10",q.head(10)),("bottom10",q.tail(10))]:
                actual=h.realized.notna()
                results.append(dict(season=y,model=model,cohort=group,n=len(h),resolved=int(actual.sum()),
                    positive=int(h.realized.gt(0).sum()),mean_realized=float(h.realized.mean()),
                    mean_forecast=float(h.surplus.mean())))
    return results

def main():
    OUT.mkdir(exist_ok=True)
    receipt=verify_inputs(ROOT)
    z=join_features(ROOT)
    predicted=pd.concat([forecast(z,y) for y in (2023,2024,2025)],ignore_index=True)
    scored=predicted[predicted.actual.notna()]
    # Benchmark exact replication before assessing new variants.
    baseline=receipt["aggregate"]
    for col,expected in [("market",baseline["market_mae"]),("blend",baseline["blend_mae"])]:
        mae=float((scored[col]-scored.actual).abs().mean())
        if len(scored)!=baseline["n"] or not np.isclose(mae,expected,atol=1e-8):raise ValueError("Baseline replication mismatch")
    # Strong outcome-invariance check: replacing all evaluation outcomes cannot change predictions for that season.
    for y in (2023,2024,2025):
        mutated=z.copy()
        mutated.loc[mutated.season.eq(y),"actual"]=9999.
        a=predicted[predicted.season.eq(y)].reset_index(drop=True)
        b=forecast(mutated,y).reset_index(drop=True)
        if not np.allclose(a[MODEL_NAMES],b[MODEL_NAMES]):raise ValueError("Evaluation outcomes affect predictions")
    metrics=score(predicted)
    selection=targets(predicted)
    result=clean(dict(experiment="FI-DRAFT-002",status="EXPLORATORY_DEVELOPMENT_REPLAY",
        source_run=49807230055,verified_source_files=len(receipt["receipts"]),
        outcome_invariance_passed=True,baseline_replicated=True,penalty=PENALTY,correction_cap=MAX_CORRECTION,
        feature_groups={"history":BASE,"volume":VOLUME,"efficiency":EFF,"momentum":TREND},
        coverage=[dict(season=y,pool=len(g),history=int(g.history_available.sum()),recorded=int(g.actual.notna().sum()),
            efficiency_complete=int(g[EFF].notna().all(axis=1).sum()),momentum_complete=int(g[TREND].notna().all(axis=1).sum())) for y,g in predicted.groupby("season")],
        metrics=metrics,targets=selection,
        limits=["2023–25 are reused development seasons, not independent holdout.",
          "ADP-derived baseline is not ESPN or expert season projections.",
          "Previous-season recorded rows are not confirmed games played; missing target outcomes not zero-imputed.",
          "Efficiency ratios require >=15 combined attempts/carries/targets; late/early comparisons require >=2 recorded rows per window.",
          "TD point residual may also contain conversions or special-teams points; not an expected-TD model.",
          "No preseason roster, injury, coaching, age, rookie college or draft-capital data used; no-history players fall back to market.",
          "Fixed ridge penalty and correction cap, position-specific fits; small historical sample; current source files retrospectively revised."]))
    (OUT/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    predicted.to_csv(OUT/"predictions.csv",index=False)
    print("DRAFT_FEATURE_RESULTS",json.dumps([m for m in result["metrics"] if m["season"]=="ALL" and m["position"]=="ALL" and m["cohort"]=="recorded"]),flush=True)
    print("DRAFT_FEATURE_COVERAGE",json.dumps(result["coverage"]),flush=True)

if __name__=="__main__":main()
