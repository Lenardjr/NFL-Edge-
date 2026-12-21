"""FI-DRAFT-009: historical analogs for discounted RB workload/upside.
Use 2018–19 to start training and 2020–25 as reused development evaluations.
No target-year data may enter the features or analog selection.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import fi_draft_decisions as d
from fi_draft_baseline import clean

OUT=Path("fi_draft_misvaluation")
OLD=Path("fi_draft_research")
EXP=Path("fi_draft_expanded")
ADP_MIN,ADP_MAX=25,124
EVAL=range(2020,2026)
K_VALUES=(20,40)
TOP=(3,5)
# Distinct groups get equal weight in distance, then fields equal weight within group.
GROUPS={
    "market": ["market","log_adp"],
    "recent": ["recent_points","recent_opp","recent_opp_rate","recent_records","recent_non_td_eff","recent_td_eff"],
    "role": ["late_opp_change","own_trade","peer_departed_share","peer_arrived_share","draft_competition"],
    "history": ["peak_points","peak_opp","peak_opp_rate","peak_records","peak_non_td_eff",
                "point_drop","opp_drop","prior_years_observed"],
}
MODELS={
    "market_analog": ("market",),
    "recent_analog": ("market","recent","role"),
    "three_year_analog": ("market","recent","role","history"),
    "price_independent_analog": ("recent","role","history"),
}
EVENT_POINTS=200.
EVENT_SURPLUS=50.
VOLUME=250.

def read_weekly():
    original=json.loads((OLD/"summary.json").read_text())
    expanded=json.loads((EXP/"summary.json").read_text())
    # Expanded manifest is already validated against committed receipt by verified_inputs().
    frames=[]
    cols=["player_id","season","week","season_type","position","attempts","carries","targets",
          "passing_tds","rushing_tds","receiving_tds","fantasy_points_ppr"]
    for y in range(2015,2026):
        name=f"weekly_{y}.csv";path=(OLD if y>=2021 else EXP/"raw_older")/name
        receipt=(original["receipts"] if y>=2021 else expanded["new_receipts"])[name]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=receipt["sha256"]:
            raise ValueError(f"Weekly source mismatch: {y}")
        a=pd.read_csv(path,usecols=cols,low_memory=False)
        assert set(a.season.dropna().unique())=={y}
        # Match existing definition of regular-season recorded weeks and season normalization.
        a=a[a.season_type.eq("REG") & a.week.between(1,17 if y<=2020 else 18) & a.player_id.notna()].copy()
        assert a.week.nunique()==(17 if y<=2020 else 18) and not a.duplicated(["player_id","week"]).any()
        for f in cols[5:]:
            a[f]=pd.to_numeric(a[f],errors="coerce")
            assert np.isfinite(a[f]).all()
        a["opp"]=a.attempts+a.carries+a.targets
        a["td_points"]=4*a.passing_tds+6*(a.rushing_tds+a.receiving_tds)
        a["non_td"]=a.fantasy_points_ppr-a.td_points
        g=a.groupby("player_id").agg(points=("fantasy_points_ppr","sum"),opp=("opp","sum"),
              records=("week","nunique"),non_td=("non_td","sum"),td=("td_points","sum")).reset_index()
        g["opp_rate"]=g.opp/g.records
        g["non_td_eff"]=np.where(g.opp>=15,g.non_td/g.opp,np.nan)
        g["td_eff"]=np.where(g.opp>=15,g.td/g.opp,np.nan)
        g[["points","opp","records"]]*=17/16 if y<=2020 else 1.
        g["season"]=y
        frames.append(g.rename(columns={"player_id":"pid"}))
    return pd.concat(frames,ignore_index=True)

def assemble(z,hist):
    rb=z[z.position.eq("RB")].copy()
    assert not hist.duplicated(["pid","season"]).any()
    hist_idx=hist.set_index(["pid","season"])
    features=[]
    for x in rb.itertuples():
        y=int(x.season)
        # Only preceding three seasons. No observed outcome implies missing, never zero.
        look=hist_idx.reindex([(x.pid,y-lag) for lag in (1,2,3)])
        recent=look.iloc[0]
        seen=look[look.points.notna()]
        earlier=look.iloc[1:];earlier=earlier[earlier.points.notna()]
        peak=seen.sort_values("opp",ascending=False,kind="stable").iloc[0] if len(seen) else pd.Series(dtype=float)
        q=dict(season=y,player_id=x.player_id,prior_years_observed=len(seen),log_adp=np.log(x.adp))
        for name in ["points","opp","opp_rate","records","non_td_eff","td_eff"]:
            q["recent_"+name]=recent[name]
        for name in ["points","opp","opp_rate","records","non_td_eff"]:
            q["peak_"+name]=peak.get(name,np.nan)
        q["point_drop"]=q["peak_points"]-q["recent_points"]
        q["opp_drop"]=q["peak_opp"]-q["recent_opp"]
        # Separate earlier proven peak (rather than highest-volume year) for transparent rebound flag.
        q["earlier_peak_points"]=earlier.points.max() if len(earlier) else np.nan
        q["earlier_peak_opp"]=earlier.opp.max() if len(earlier) else np.nan
        # For the rule, require both points and volume in the SAME earlier year.
        q["rebound_flag"]=bool(np.isfinite(recent.points) and len(earlier) and
             ((earlier.points>=EVENT_POINTS)&(earlier.opp>=VOLUME)&(earlier.points-recent.points>=EVENT_SURPLUS)).any())
        features.append(q)
    b=rb.merge(pd.DataFrame(features),on=["season","player_id"],validate="one_to_one")
    # Confirm exact prior-season reconstruction including absence.
    assert np.allclose(b.previous_points,b.recent_points,equal_nan=True,atol=1e-8)
    assert np.allclose(b.prior_opp,b.recent_opp,equal_nan=True,atol=1e-8)
    assert np.allclose(b.prior_recorded_weeks,b.recent_records,equal_nan=True,atol=1e-8)
    # Outcomes have their own explicitly separated columns and never enter features.
    targets=hist[["pid","season","points","opp","records"]].rename(columns={"points":"grade_points","opp":"grade_opp","records":"grade_records"})
    b=b.merge(targets,on=["pid","season"],how="left",validate="many_to_one")
    assert np.allclose(b.actual,b.grade_points,equal_nan=True,atol=1e-8)
    b["event"]=np.where(b.actual.notna(),((b.actual>=EVENT_POINTS)&(b.actual-b.market>=EVENT_SURPLUS)).astype(float),np.nan)
    b["volume_event"]=np.where(b.grade_opp.notna(),(b.grade_opp>=VOLUME).astype(float),np.nan)
    return b

def matrix(train,test,groups):
    xa=[];xb=[]
    for group in groups:
        fields=GROUPS[group]
        a=train[fields].to_numpy(float);b=test[fields].to_numpy(float)
        w=np.sqrt(1./(2*len(fields)))
        for j in range(len(fields)):
            x=a[:,j];v=b[:,j];valid=np.isfinite(x)
            m=x[valid].mean() if valid.any() else 0.
            sd=max(x[valid].std() if valid.any() else 0.,1e-6)
            xa += [w*np.clip((np.where(valid,x,m)-m)/sd,-3,3),w*(~valid)]
            xb += [w*np.clip((np.where(np.isfinite(v),v,m)-m)/sd,-3,3),w*(~np.isfinite(v))]
    return np.column_stack(xa),np.column_stack(xb)

def analog(train,test,groups,k):
    assert train.season.max()<test.season.min()
    assert len(train)>=k
    a,b=matrix(train,test,groups)
    dist=((b[:,None,:]-a[None,:,:])**2).sum(axis=2)
    # Stable tie-break by canonical train row order; no outcomes used to choose neighbors.
    ix=np.argsort(dist,axis=1,kind="stable")[:,:k]
    points=train.actual.to_numpy(float)[ix]
    volume=train.grade_opp.to_numpy(float)[ix]
    threshold=np.maximum(EVENT_POINTS,test.market.to_numpy(float)+EVENT_SURPLUS)
    p=(points>=threshold[:,None]).mean(axis=1)
    # Shared outcome draws preserve correlation between actual total volume and fantasy points.
    return pd.DataFrame(dict(probability=p,volume_probability=(volume>=VOLUME).mean(axis=1),
       low=np.quantile(points,.2,axis=1),median=np.quantile(points,.5,axis=1),high=np.quantile(points,.8,axis=1),
       analog_mean=points.mean(axis=1),volume_mean=volume.mean(axis=1),
       analog_distance=np.take_along_axis(dist,ix,axis=1).mean(axis=1),
       first_analog_year=train.season.to_numpy()[ix].min(axis=1),
       last_analog_year=train.season.to_numpy()[ix].max(axis=1)),index=test.index)

def predict(b):
    eligible=b[b.adp.between(ADP_MIN,ADP_MAX)&b.recent_points.notna()].copy()
    preds=[];coverage=[]
    for y in EVAL:
        train=eligible[eligible.season.lt(y)&eligible.actual.notna()&eligible.grade_opp.notna()].sort_values(["season","player_id"])
        test=eligible[eligible.season.eq(y)].sort_values(["adp","player_id"])
        coverage.append(dict(season=y,all_discounted=int(b.season.eq(y).mul(b.adp.between(ADP_MIN,ADP_MAX)).sum()),
            with_prior=len(test),resolved=int(test.actual.notna().sum()),prior_multiple=int(test.prior_years_observed.ge(2).sum()),
            training=len(train),rebound_flags=int(test.rebound_flag.sum())))
        for k in K_VALUES:
            for model,groups in MODELS.items():
                pred=analog(train,test,groups,k)
                mutated=test.assign(actual=9999.,grade_points=9999.,grade_opp=9999.,grade_records=9999.,event=1.,volume_event=1.)
                pd.testing.assert_frame_equal(pred,analog(train,mutated,groups,k))
                p=test[["season","player_id","name","adp","market","actual","grade_opp","event","volume_event","prior_years_observed",
                       "rebound_flag","earlier_peak_points","earlier_peak_opp","recent_points","recent_opp"]].join(pred)
                p["score"]=p.probability;p["tie"]=p.analog_mean-p.market
                p["model"]=model;p["k"]=k
                preds.append(p)
        for model,key in [("earliest_adp", -test.adp),("blend_surplus",test.blend-test.market),
                          ("peak_surplus",test.peak_points-test.market)]:
            p=test[["season","player_id","name","adp","market","actual","grade_opp","event","volume_event","prior_years_observed",
                    "rebound_flag","earlier_peak_points","earlier_peak_opp","recent_points","recent_opp"]].copy()
            p["score"]=key;p["tie"]=-p.adp;p["model"]=model;p["k"]=0;preds.append(p)
        print("MISVALUATION_YEAR",y,coverage[-1],flush=True)
    return pd.concat(preds,ignore_index=True),coverage

def summarize(p,coverage):
    results=[];prob_metrics=[];selected=[]
    for (model,k),g in p.groupby(["model","k"]):
        for top in TOP:
            # Ranking across all available candidates BEFORE filtering unobserved outcomes.
            ranked=g.sort_values(["season","score","tie","adp","player_id"],ascending=[True,False,False,True,True])
            q=ranked.groupby("season",sort=False).head(top).copy()
            q["top"]=top;selected.append(q)
            resolved=q[q.actual.notna()]
            yearly=resolved.groupby("season").event.mean()
            results.append(dict(model=model,k=int(k),top=top,slots=len(q),resolved=len(resolved),
               hits=int(resolved.event.sum()),hit_rate=resolved.event.mean(),
               conservative_hit_rate=resolved.event.sum()/len(q),volume_hits=int(resolved.volume_event.sum()),
               mean_actual=resolved.actual.mean(),mean_surplus=(resolved.actual-resolved.market).mean(),
               by_year={str(y):v for y,v in yearly.items()},
               captured_events=int(resolved.event.sum()),all_resolved_events=int(g.event.sum())))
        if model not in MODELS:continue
        q=g[g.actual.notna()]
        pbr=((q.probability-q.event)**2)
        vbr=((q.volume_probability-q.volume_event)**2)
        bands=[]
        for name,sub in q.groupby(pd.cut(q.probability,[-.001,.25,.5,.75,1],include_lowest=True),observed=True):
            bands.append(dict(band=str(name),n=len(sub),forecast=sub.probability.mean(),observed=sub.event.mean()))
        prob_metrics.append(dict(model=model,k=int(k),n=len(q),event_brier=pbr.mean(),volume_brier=vbr.mean(),
             mean_probability=q.probability.mean(),actual_rate=q.event.mean(),p20_p80_coverage=((q.actual>=q.low)&(q.actual<=q.high)).mean(),
             mean_interval_width=(q.high-q.low).mean(),mean_error=(q.analog_mean-q.actual).abs().mean(),bands=bands))
    # One copy per player-season for transparent rebound evidence.
    one=p[p.model.eq("earliest_adp")].copy()
    subsets=[]
    for flag,g in one.groupby("rebound_flag"):
        q=g[g.actual.notna()]
        subsets.append(dict(rebound_flag=bool(flag),n=len(g),resolved=len(q),hits=int(q.event.sum()),
             hit_rate=q.event.mean(),volume_hits=int(q.volume_event.sum()),mean_surplus=(q.actual-q.market).mean()))
    return clean(dict(experiment="FI-DRAFT-009",status="EXPLORATORY_REUSED_SEASONS",
       source_role_run=49859236730,adp_range=[ADP_MIN,ADP_MAX],evaluation=list(EVAL),
       event={"points_at_least":EVENT_POINTS,"versus_market_at_least":EVENT_SURPLUS},
       volume_threshold=VOLUME,groups=GROUPS,models=MODELS,k=K_VALUES,coverage=coverage,
       ranking_results=results,probability_metrics=prob_metrics,rebound_evidence=subsets,
       limits=["2018–25 previously examined seasons; 2020–25 reused evaluations. Not independent validation.",
       "RBs ADP 25–124, prior-season recorded history required. No rookies or absent-history predictions; current 2026 case not in model.",
       "All weekly source digests verified. Prior features stop before evaluation season; older-season totals normalized to 17 games.",
       "Recorded scoring weeks are not verified games active or injury absences. Rebound flag is a prior production decline, not a medical claim.",
       "KNN historical analog frequencies and quantiles are not calibrated real-world odds; shared player/year outcomes are dependent.",
       "Fixed 20/40 neighbor count and top 3/5 explored, no chosen winner or parameter promotion.",
       "Missing outcomes excluded from observed hit rate but retained as selected slots in conservative rate. No 0 imputation.",
       "Event is 200+ season PPR and 50+ points above archived market expectation, not overall rank or actual weekly lineup win."])),pd.concat(selected,ignore_index=True)

def main():
    z=d.verified_inputs();hist=read_weekly();b=assemble(z,hist)
    # Test year features cannot change when raw target season is modified; target grading intentionally excluded.
    for y in EVAL:
        subset=z[z.season.eq(y)].copy()
        mutated=hist.copy();mutated.loc[mutated.season.eq(y),"opp"]+=1000.
        a=assemble(subset,hist);c=assemble(subset,mutated)
        fields=list(dict.fromkeys([f for v in GROUPS.values() for f in v]+["rebound_flag","earlier_peak_points","earlier_peak_opp"]))
        pd.testing.assert_frame_equal(a[fields],c[fields])
    p,coverage=predict(b)
    assert not p.duplicated(["season","player_id","model","k"]).any()
    s,selected=summarize(p,coverage)
    OUT.mkdir(exist_ok=True)
    b.to_csv(OUT/"player_features_and_grades.csv",index=False)
    p.to_csv(OUT/"predictions.csv",index=False);selected.to_csv(OUT/"watchlists.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(s,indent=2,allow_nan=False)+"\n")
    print("MISVALUATION_SOURCE_AND_OUTCOME_INVARIANCE_PASS",flush=True)
    print("MISVALUATION_RESULTS",json.dumps(s),flush=True)
if __name__=="__main__":main()
