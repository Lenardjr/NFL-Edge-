"""FI-DRAFT-008: earlier vs cheaper RB, distinguish price from production.
No 2026 labels used. Reused development years, not independent validation.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_draft_decisions as d
from fi_draft_baseline import clean

OUT=Path("fi_draft_headtohead")
# Freeze before grading; align with round-two and wide-discount decisions.
COHORTS={"near":(1,60,24.),"round2_wide":(9,24,100.)}
MODELS=["market","blend","ridge_history","ridge_volume","ridge_efficiency","ridge_momentum","ridge_all","role_all","combined","prior_points","market_free"]
FEATURES=["previous_points","prior_recorded_weeks","prior_opp_per_record",
          "prior_non_td_ppr_per_opp","prior_td_ppr_per_opp","late_opp_change",
          "late_ppr_change","late_record_fraction","own_trade","peer_departed_share",
          "peer_arrived_share","draft_competition"]
PENALTY=15.
MARGINS=(0.,20.,50.)

def independent_fit(history,target):
    # Non-market forecast: ridge with train-only scaling/imputation and
    # explicit missing flags. Annual expanding fit, no target-year labels.
    train=history[history.actual.notna() & history.previous_points.notna()]
    if len(train)<20:raise ValueError("Too few prior-season training rows")
    a=train[FEATURES].to_numpy(float);b=target[FEATURES].to_numpy(float)
    xa=[np.ones(len(a))];xb=[np.ones(len(b))]
    for j in range(a.shape[1]):
        x=a[:,j];v=b[:,j];valid=np.isfinite(x)
        m=x[valid].mean() if valid.any() else 0.
        sd=max(x[valid].std() if valid.any() else 0.,1e-6)
        xa += [np.clip((np.where(valid,x,m)-m)/sd,-3,3), (~valid).astype(float)]
        xb += [np.clip((np.where(np.isfinite(v),v,m)-m)/sd,-3,3), (~np.isfinite(v)).astype(float)]
    xa=np.column_stack(xa);xb=np.column_stack(xb)
    p=PENALTY*np.eye(xa.shape[1]);p[0,0]=0
    coef=np.linalg.solve(xa.T@xa+p,xa.T@train.actual.to_numpy(float))
    predict=np.maximum(0,xb@coef)
    return np.where(target.previous_points.notna(),predict,np.nan)

def add_forecasts(z):
    rb=z[z.position.eq("RB")].copy()
    rb["prior_points"]=rb.previous_points
    rb["market_free"]=np.nan
    for y in sorted(rb.season.unique()):
        if y==2018:continue # no earlier rows in verified prediction archive
        h=rb[rb.season.lt(y)]
        q=rb[rb.season.eq(y)]
        rb.loc[q.index,"market_free"]=independent_fit(h,q)
        assert np.array_equal(independent_fit(h,q),independent_fit(h,q.assign(actual=9999.)),equal_nan=True)
    return rb

def pairs(rb):
    records=[]
    for y,g in rb.groupby("season"):
        if y<2019:continue
        g=g.sort_values(["adp","player_id"]).reset_index(drop=True)
        for label,(lo,hi,gap) in COHORTS.items():
            for i,x in g.iterrows():
                if not lo<=x.adp<=hi:continue
                for _,v in g.iloc[i+1:].iterrows():
                    if not 0<v.adp-x.adp<=gap:continue
                    if label=="round2_wide" and v.adp<=24:continue
                    r=dict(season=int(y),cohort=label,early_id=int(x.player_id),cheap_id=int(v.player_id),
                            early_name=x["name"],cheap_name=v["name"],early_adp=x.adp,cheap_adp=v.adp,
                            actual_gap=v.actual-x.actual,early_actual=x.actual,cheap_actual=v.actual)
                    for m in MODELS:r[m]=v[m]-x[m]
                    records.append(r)
    return pd.DataFrame(records)

def summary(p):
    counts=[];results=[]
    for cohort,g in p.groupby("cohort"):
        recorded=g[g.actual_gap.notna()]
        common=recorded.dropna(subset=MODELS)
        counts.append(dict(cohort=cohort,attempts=len(g),recorded=len(recorded),common=len(common),
          market_worse=int(common.actual_gap.gt(0).sum()),market_worse_50=int(common.actual_gap.ge(50).sum()),
          cheap_win_rate=common.actual_gap.gt(0).mean(),
          market_pair_accuracy=(common.actual_gap.lt(0).mean()+.5*common.actual_gap.eq(0).mean()),
          mean_market_regret=common.actual_gap.clip(lower=0).mean()))
        for model in MODELS:
            for cutoff in MARGINS:
                q=common
                override=q[model]>cutoff
                gap=q.actual_gap
                change=gap.where(override,0)
                choice_correct=((gap.gt(0)&override)|(gap.lt(0)&~override)).astype(float)+.5*gap.eq(0)
                yearly=change.groupby(q.season).mean()
                # Capture large upsets among all 50+ cheaper wins; also costly errors.
                results.append(dict(cohort=cohort,model=model,margin=cutoff,n=len(q),
                    overrides=int(override.sum()), wins=int((override&gap.gt(0)).sum()),
                    losses=int((override&gap.lt(0)).sum()),accuracy=choice_correct.mean(),
                    mean_pair_gain=change.mean(),mean_override_gain=gap[override].mean(),
                    capture_50=int((override&gap.ge(50)).sum()),false_override_50=int((override&gap.le(-50)).sum()),
                    positive_years=int(yearly.gt(0).sum()),by_year={str(y):v for y,v in yearly.items()}))
    return clean(dict(experiment="FI-DRAFT-008",status="EXPLORATORY_REUSED_SEASONS",cohorts=COHORTS,models=MODELS,
              margins=MARGINS,penalty=PENALTY,market_free_features=FEATURES,counts=counts,results=results,
              limits=["2019-25 reused seasons; pair rows share players and season outcomes, not independent.",
                      "Earlier ADP anchors across 1-60 with next 24 picks, or 9-24 with later ADP <= anchor+100 and >24. Not actual pick availability.",
                      "Same-year archived model predictions; market-free expanding fit uses verified archive prior-year rows only, 2018 training only.",
                      "Market-free model uses prior recorded PPR and role/efficiency data, not ADP. Rookie/missing history pairs excluded from common support.",
                      "Exact season-total PPR comparison, no roster or lineup simulations; missing outcomes not imputed. No 2026 data or tuning on the user case.",
                      "Marginal cutoffs are exploratory preselected sensitivity levels; no statistical or live superiority claim."]))

def main():
    z=d.verified_inputs();rb=add_forecasts(z);p=pairs(rb);s=summary(p)
    assert p.duplicated(["season","cohort","early_id","cheap_id"]).sum()==0
    assert (p.cheap_adp>p.early_adp).all()
    assert len(p)>0
    OUT.mkdir(exist_ok=True);p.to_csv(OUT/"pairs.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(s,indent=2,allow_nan=False)+"\n")
    print("HEAD_TO_HEAD_OUTCOME_INVARIANCE_PASS",flush=True)
    print("HEAD_TO_HEAD_RESULTS",json.dumps(s),flush=True)
if __name__=="__main__":main()
