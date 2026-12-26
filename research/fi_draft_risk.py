"""FI-DRAFT-014: empirical prediction distributions and two-pick draft packages.
Development replay, 2020–21 initial residual archive; 2022–25 rolling test.
All scores for season y use point forecasts and residuals dated < y.
"""
from pathlib import Path
import json, hashlib
import numpy as np
import pandas as pd
import fi_draft_decisions as d
from fi_draft_baseline import clean

OUT=Path("fi_draft_risk")
ALLOC=Path("fi_draft_allocation")
RECEIPT=Path("data/fi_draft_research/allocation-run-51869409314-1.json")
MODELS=("market","hybrid_direct","hybrid_factor")
EVAL=range(2022,2026)
SHRINK=30.
RISK=.25
PAIR_MIN=.60
DRAWS=48
REPS=3
SEED=20261225
BANDS=(0,24,60,124,10000)

def price_band(adp): return int(np.searchsorted(BANDS[1:],adp,side="left"))

def distribution(train,forecast,adp):
    """Blend within-band empirical errors with pooled errors; clamp PPR at zero.
    All residuals are genuinely rolling prior-year prediction errors, not fit errors.
    """
    assert len(train)>=20
    r=train.actual.to_numpy(float)-train.forecast.to_numpy(float)
    band=train.adp.map(price_band).eq(price_band(adp)).to_numpy()
    n=int(band.sum())
    local=n/(n+SHRINK)
    w=np.repeat((1-local)/len(r),len(r))
    if n:w[band]+=local/n
    value=np.maximum(0,forecast+r)
    idx=np.argsort(value,kind="stable")
    assert np.isclose(w.sum(),1)
    return value[idx],w[idx],n

def quantile(v,w,p):return float(v[min(np.searchsorted(np.cumsum(w),p,side="left"),len(v)-1)])

def stats(v,w,market):
    # A breakout exactly matches the preceding research definition.
    return dict(mean=float(w@v),p20=quantile(v,w,.2),p50=quantile(v,w,.5),p80=quantile(v,w,.8),
                outperform=float(w[v>market].sum()),breakout=float(w[v>=max(200,market+50)].sum()),
                bust=float(w[v<=market-50].sum()),shortfall=float(w@np.maximum(market-v,0)))

def crps(v,w,y):
    # weighted E|X-y| - .5 E|X-X'|, using sorted cumulative weights
    cw=np.cumsum(w)-w;cx=np.cumsum(w*v)-w*v
    return float(w@np.abs(v-y)-w@(v*cw-cx))

def probability_greater(v,w,u,q,margin=0.):
    # P(V-U > margin), independent draws from each player's marginal residual model.
    c=np.r_[0,np.cumsum(q)]
    return float(w@c[np.searchsorted(u,v-margin,side="left")])

def load_verified():
    archived=json.loads((ALLOC/"summary.json").read_text())
    stored=json.loads(RECEIPT.read_text())
    assert archived==stored,"Phase 13 receipt mismatch"
    a=pd.read_csv(ALLOC/"rolling_predictions.csv",low_memory=False)
    a=a[a.model.isin(MODELS)].copy()
    assert a.groupby("model").size().eq(304).all() and not a.duplicated(["season","player_id","model"]).any()
    # Validate identity, market and outcomes against the underlying committed role receipt.
    z=d.verified_inputs()
    check=a.merge(z[["season","player_id","position","adp","market","actual"]],
                  on=["season","player_id"],suffixes=("","_source"),validate="many_to_one")
    assert len(check)==len(a) and check.position.eq("RB").all()
    for col in ("adp","market","actual"):assert np.allclose(check[col],check[col+"_source"],equal_nan=True)
    # Model-specific residuals for prior-history RBs, plus market-only non-RBs and
    # RBs without prior history to provide a complete synthetic draft board.
    a=a.rename(columns={"projected_points":"forecast"})
    a["position"]="RB";a["pool"]="rb_history"
    hist_keys=set(map(tuple,a[["season","player_id"]].drop_duplicates().to_numpy()))
    market_other=z[z.position.isin(["RB","WR","TE","QB"]) & z.season.between(2020,2025)].copy()
    key=list(zip(market_other.season,market_other.player_id))
    market_other=market_other.loc[[x not in hist_keys for x in key]].copy()
    market_other["forecast"]=market_other.market
    market_other["model"]="market"
    market_other["pool"]=market_other.position.where(market_other.position.ne("RB"),"rb_no_history")
    cols=["season","player_id","name","position","adp","market","actual","forecast","model","pool"]
    return z,pd.concat([a[cols],market_other[cols]],ignore_index=True)

def make_predictions(data,years=EVAL):
    rows=[];distributions={}
    for y in years:
        tr=data[data.season.lt(y)&data.actual.notna()]
        q=data[data.season.eq(y)]
        for (model,pool),g in q.groupby(["model","pool"]):
            train=tr[tr.model.eq(model)&tr.pool.eq(pool)]
            fallback=False
            if len(train)<20:
                assert model=="market" and pool=="rb_no_history"
                train=tr[tr.model.eq("market")&tr.position.eq("RB")]
                fallback=True
            for r in g.itertuples():
                v,w,n=distribution(train,r.forecast,r.adp)
                st=stats(v,w,r.market)
                distributions[y,r.player_id,model]=(v,w)
                rows.append(dict(season=y,player_id=r.player_id,name=r.name,position=r.position,
                    adp=r.adp,market=r.market,model=model,pool=pool,forecast=r.forecast,
                    calibration_n=len(train),band_n=n,fallback=fallback,
                    **st,risk_score=st["mean"]-RISK*st["shortfall"],
                    # actual and grade fields ONLY after forecasting
                    actual=r.actual,crps=crps(v,w,r.actual) if np.isfinite(r.actual) else np.nan))
        print("RISK_YEAR",y,"player-model rows",len(q),flush=True)
    return pd.DataFrame(rows),distributions

def event_labels(g):
    return g.assign(outperform_event=g.actual.gt(g.market),
        breakout_event=g.actual.ge(np.maximum(200.,g.market+50)),
        bust_event=g.actual.le(g.market-50))

def individual_metrics(g):
    q=event_labels(g[g.actual.notna()].copy())
    ret=dict(slots=len(g),resolved=len(q),mae=float((q["mean"]-q.actual).abs().mean()),
             raw_mae=float((q.forecast-q.actual).abs().mean()),crps=q.crps.mean(),
             central60_coverage=((q.actual>=q.p20)&(q.actual<=q.p80)).mean(),
             central60_width=(q.p80-q.p20).mean())
    for e in ("outperform","breakout","bust"):
        actual=q[e+"_event"]
        ret[e]=dict(brier=((q[e]-actual)**2).mean(),forecast=q[e].mean(),observed=actual.mean(),
            bins=[dict(band=str(b),n=len(t),forecast=t[e].mean(),observed=t[e+"_event"].mean())
                for b,t in q.groupby(pd.cut(q[e],[-.001,.2,.4,.6,.8,1.001]),observed=True)])
    return clean(ret)

def picks(g):
    out={}
    for method in ("market_order","expected_surplus","breakout_probability","risk_adjusted_surplus"):
        h=g.copy()
        h["score"]={"market_order":-h.adp,"expected_surplus":h["mean"]-h.market,
                    "breakout_probability":h.breakout, "risk_adjusted_surplus":h.risk_score-h.market}[method]
        h=h.sort_values(["season","score","adp","player_id"],ascending=[True,False,True,True]).groupby("season").head(5)
        q=event_labels(h[h.actual.notna()])
        out[method]=clean(dict(slots=len(h),resolved=len(q),breakouts=int(q.breakout_event.sum()),busts=int(q.bust_event.sum()),
          mean_surplus=(q.actual-q.market).mean(),mean_points=q.actual.mean(),mean_adp=q.adp.mean()))
    return out

def matched_watchlist(pred):
    """Hold selection count in each 24-pick ADP band fixed by season.
    Compare hybrid value shortlist to strongest market-residual expected-surplus
    choices at the same approximate acquisition cost; overlap allowed.
    """
    g=pred[pred.pool.eq("rb_history")&pred.adp.between(25,124)].copy()
    g["cost_band"]=pd.cut(g.adp,[24,48,72,96,124],include_lowest=True)
    g["surplus"]=g["mean"]-g.market
    rows=[]
    for model in ("hybrid_direct","hybrid_factor"):
        hybrid=g[g.model.eq(model)].sort_values(["season","surplus","adp","player_id"],ascending=[True,False,True,True]).groupby("season").head(5)
        baseline=g[g.model.eq("market")]
        for (y,band),t in hybrid.groupby(["season","cost_band"],observed=True):
            u=baseline[baseline.season.eq(y)&baseline.cost_band.eq(band)].sort_values(["surplus","adp","player_id"],ascending=[False,True,True]).head(len(t))
            assert len(u)==len(t)
            for name,q in [("hybrid",t),("matched_market",u)]:
                rows.append(q.assign(comparison=model,policy=name))
    out=pd.concat(rows,ignore_index=True)
    summary=[]
    for (model,policy),g in out.groupby(["comparison","policy"]):
        q=event_labels(g[g.actual.notna()])
        summary.append(clean(dict(model=model,policy=policy,slots=len(g),resolved=len(q),breakouts=int(q.breakout_event.sum()),
            busts=int(q.bust_event.sum()),mean_surplus=(q.actual-q.market).mean(),mean_points=q.actual.mean(),mean_adp=q.adp.mean(),
            by_year={str(k):float((t.actual-t.market).mean()) for k,t in q.groupby("season")})))
    return out,summary

def pair_predictions(pred,ds):
    rows=[]
    for (y,model),g in pred[pred.pool.eq("rb_history")].groupby(["season","model"]):
        g=g.sort_values(["adp","player_id"]).rename(columns={"mean":"corrected_mean"});rr=list(g.itertuples())
        for ix,a in enumerate(rr):
            for b in rr[ix+1:]:
                gap=b.adp-a.adp
                if gap<=0:continue
                cohorts=[]
                if a.adp<=60 and gap<=24:cohorts.append("near")
                if 9<=a.adp<=24 and b.adp>24 and gap<=100:cohorts.append("round2_wide")
                if not cohorts:continue
                v,w=ds[y,b.player_id,model];u,q=ds[y,a.player_id,model]
                prob=probability_greater(v,w,u,q)
                for c in cohorts:
                    rows.append(dict(season=y,model=model,cohort=c,early_id=a.player_id,cheap_id=b.player_id,
                        early_name=a.name,cheap_name=b.name,early_adp=a.adp,cheap_adp=b.adp,
                        predicted_gap=b.corrected_mean-a.corrected_mean,
                        raw_gap=b.forecast-a.forecast,prob=prob,actual_gap=b.actual-a.actual))
    return pd.DataFrame(rows)

def pair_summary(p):
    out=[]
    for (model,c),g in p.groupby(["model","cohort"]):
        q=g[g.actual_gap.notna()].copy();a=q.actual_gap
        pwin=q.prob
        r=dict(model=model,cohort=c,slots=len(g),resolved=len(q),cheap_win_rate=a.gt(0).mean(),
            pair_brier=((pwin-a.gt(0))**2).mean(),mean_pwin=pwin.mean(),market_accuracy=a.lt(0).mean()+.5*a.eq(0).mean())
        for k,choose in [("mean",q.predicted_gap>0),("risk60",(q.predicted_gap>0)&(pwin>=PAIR_MIN))]:
            edge=a.where(choose,0)
            r[k]=dict(overrides=int(choose.sum()),wins=int((choose&a.gt(0)).sum()),losses=int((choose&a.lt(0)).sum()),
               mean_gain=edge.mean(),mean_override_gain=a[choose].mean(),big_wins=int((choose&a.ge(50)).sum()),
               big_losses=int((choose&a.le(-50)).sum()),by_year={str(y):v for y,v in edge.groupby(q.season).mean().items()})
        out.append(clean(r))
    return out

def package_tests(z,pred,years=EVAL):
    """Round-two RB-now vs receiver-now, then opposite position next turn.
    Synthetic opponents use noisy ADP order, no roster rules (first 3 rounds).
    Realized synthetic board separated from inner availability draws.
    Each path evaluates independent common draws; no actuals in selection.
    """
    records=[]
    for y in years:
        zz=z[z.season.eq(y)].sort_values(["adp","player_id"]).reset_index(drop=True)
        a=zz.adp.to_numpy(float);raw=zz.draft_std.to_numpy(float)
        sd=np.where(np.isfinite(raw)&(raw>=0),raw,np.maximum(1,a*.1))
        pos=zz.position.to_numpy(); ids=zz.player_id.to_numpy(int); act=zz.actual.to_numpy(float)
        pm=pred[pred.season.eq(y)&pred.model.eq("market")].set_index("player_id")
        h=pred[pred.season.eq(y)&pred.model.eq("hybrid_direct")].set_index("player_id")
        assert set(pm.index)==set(ids)
        mm=pm.loc[ids,"mean"].to_numpy();mr=pm.loc[ids,"risk_score"].to_numpy()
        hm=h["mean"].reindex(ids).fillna(pd.Series(mm,index=ids)).to_numpy()
        hr=h["risk_score"].reindex(ids).fillna(pd.Series(mr,index=ids)).to_numpy()
        strategies={"market_mean":mm,"hybrid_mean":hm,"hybrid_risk":hr}
        for name,n in [("8_combined",8),("12_standard",12)]:
            rec=np.isin(pos,["WR","TE"] if n==8 else ["WR"])
            rb=pos=="RB"
            for seat in range(n):
                # 1-indexed snake picks: round2=2n-seat; round3=2n+seat+1.
                turn=2*n-seat; gap=2*seat
                for rep in range(REPS):
                    rng=np.random.default_rng(np.random.SeedSequence([SEED,y,n,seat,rep]))
                    real=np.argsort(a+rng.normal(size=len(a))*sd,kind="stable")
                    # First pick follows market ADP; same observed round2 board for policies.
                    remaining=np.ones(len(a),bool)
                    remaining[real[:seat]]=False
                    first=np.flatnonzero(remaining)[0];remaining[first]=False
                    opponents=real[remaining[real]]
                    remaining[opponents[:turn-2-seat]]=False
                    assert remaining.sum()==len(a)-turn+1
                    window=np.flatnonzero(remaining)[:2*n]
                    first_choices={"rb_now":window[rb[window]],"rec_now":window[rec[window]]}
                    # At next turn take opposite position from two-round remaining ADP window.
                    if not all(len(x) for x in first_choices.values()):continue
                    inner=np.argsort(a[None,:]+rng.normal(size=(DRAWS,len(a)))*sd[None,:],axis=1,kind="stable")
                    def next_window(pick,order,opposite):
                        avail=remaining.copy();avail[pick]=False
                        t=order[avail[order]][:gap];avail[t]=False
                        w=np.flatnonzero(avail)[:2*n]
                        # The position requirement may be unavailable inside window;
                        # extend to earliest eligible opposite position rather than drop the state.
                        w=w[opposite[w]]
                        if not len(w):w=np.flatnonzero(avail&opposite)[:1]
                        assert len(w)
                        return w
                    for model,score in strategies.items():
                        paths={}
                        for path,cands in first_choices.items():
                            opp=rec if path=="rb_now" else rb
                            opt=[]
                            for pick in cands:
                                nexts=[w[np.argmax(score[w])] for order in inner for w in [next_window(pick,order,opp)]]
                                opt.append((score[pick]+score[nexts].mean(),int(pick),nexts))
                            exp,pick,nexts=max(opt,key=lambda x:(x[0],-x[1]))
                            # Selection complete; realized synthetic order only grades the chosen path.
                            w=next_window(pick,real,opp);j=int(w[np.argmax(score[w])])
                            value=act[pick]+act[j] if np.isfinite(act[[pick,j]]).all() else np.nan
                            paths[path]=(exp,pick,j,value)
                        chosen=max(paths,key=lambda path:paths[path][0])
                        for path,(exp,pick,j,value) in paths.items():
                            records.append(dict(season=y,format=name,seat=seat+1,rep=rep,model=model,
                                strategy=path,selected=path==chosen,expected_score=exp,first=ids[pick],next=ids[j],
                                first_name=zz.name.iloc[pick],next_name=zz.name.iloc[j],actual=value,turn=turn,gap=gap))
        print("PACKAGE_YEAR",y,flush=True)
    return pd.DataFrame(records)

def package_summary(pack):
    out=[]
    key=["season","format","seat","rep"]
    for fmt,g in pack.groupby("format"):
        q=g[g.selected].pivot(index=key,columns="model",values="actual")
        market=g[g.model.eq("market_mean")].pivot(index=key,columns="strategy",values="actual")
        joined=q.join(market.rename(columns={"rb_now":"always_rb_now","rec_now":"always_rec_now"}))
        common=joined.dropna()
        for model in ("hybrid_mean","hybrid_risk","always_rb_now","always_rec_now"):
            delta=common[model]-common.market_mean
            out.append(clean(dict(format=fmt,policy=model,states=len(joined),common=len(common),
                average_points=common[model].mean(),market_points=common.market_mean.mean(),gain=delta.mean(),
                win_rate=delta.gt(0).mean(),tie_rate=delta.eq(0).mean(),by_year={str(y):v for y,v in delta.groupby(level="season").mean().items()})))
        for model,t in g[g.selected].groupby("model"):
            out.append(clean(dict(format=fmt,policy=model,states=len(t),choose_wait=int(t.strategy.eq("rec_now").sum()),
                 resolved=int(t.actual.notna().sum()))))
    return out

def main():
    z,data=load_verified()
    pred,ds=make_predictions(data)
    # Mutate 2022 labels and recompute every distribution with earlier residuals.
    changed=data.copy()
    changed.loc[changed.season.eq(2022),"actual"]=99999.
    m22,ds22=make_predictions(changed,years=(2022,))
    comparable=[c for c in pred.columns if c not in ("actual","crps")]
    pd.testing.assert_frame_equal(pred[pred.season.eq(2022)][comparable].reset_index(drop=True),m22[comparable])
    for k,(v,w) in ds22.items():
        v0,w0=ds[k];assert np.array_equal(v,v0) and np.array_equal(w,w0)
    cohorts={"all":pred[pred.pool.eq("rb_history")],"discounted":pred[pred.pool.eq("rb_history")&pred.adp.between(25,124)]}
    m={c:{k:individual_metrics(t) for k,t in g.groupby("model")} for c,g in cohorts.items()}
    watch={k:picks(t) for k,t in cohorts["discounted"].groupby("model")}
    matched,matched_summary=matched_watchlist(pred)
    pair=pair_predictions(pred,ds)
    assert not pair.duplicated(["season","model","cohort","early_id","cheap_id"]).any()
    pack=package_tests(z,pred)
    mutated_z=z.copy();mutated_z.loc[mutated_z.season.eq(2022),"actual"]=99999.
    pack22=package_tests(mutated_z,m22,years=(2022,))
    pd.testing.assert_frame_equal(pack[pack.season.eq(2022)].drop(columns="actual").reset_index(drop=True),pack22.drop(columns="actual"))
    print("RISK_OUTCOME_INVARIANCE_PASS",flush=True)
    s=clean(dict(experiment="FI-DRAFT-014",status="EXPLORATORY_REUSED_SEASONS_NO_PROMOTION",
        evaluation=list(EVAL),residual_seed=[2020,2021],outcome_invariance_passed=True,model_inputs_receipt=str(RECEIPT),
        allocation_predictions_sha256=hashlib.sha256((ALLOC/"rolling_predictions.csv").read_bytes()).hexdigest(),
        band_edges=BANDS,shrink_pseudocount=SHRINK,risk_penalty=RISK,pair_threshold=PAIR_MIN,
        metrics=m,watchlist=watch,matched_watchlist=matched_summary,pairs=pair_summary(pair),packages=package_summary(pack),
        package_draws=DRAWS,package_reps=REPS,package_seed=SEED,
        limitations=["All years reused; initial residual sample only two seasons, no unseen validation.",
            "Marginal empirical residual distributions with 30 pooled pseudo-observations; clipped at zero, no injury diagnosis, no true parametric certainty.",
            "Outperform = points above prior-fit market, bust = at least 50 points below; not medical or actual ESPN rankings. Breakout = >=200 and >=50 above market.",
            "Pair probability assumes independent player residual draws; pair rows share outcomes and are not independent observations. No inferential claims.",
            "Synthetic round-two board from noisy 12-team archival ADP; opponent roster constraints absent, availability not validated against actual drafts. 48 inner draws; two-pick sum only, not weekly starters or league wins.",
            "Risk coefficient and probability threshold chosen for transparent sensitivity, not calibrated to user utility. Market uses same residual method and broad coverage; missing RB history uses market fallback; unresolved outcomes not zero-filled.",
            "No 2026 outcomes used, no customer/production promotion."] ))
    OUT.mkdir(exist_ok=True)
    pred.to_csv(OUT/"player_distributions.csv",index=False)
    pair.to_csv(OUT/"pair_probabilities.csv",index=False)
    matched.to_csv(OUT/"matched_watchlists.csv",index=False)
    pack.to_csv(OUT/"draft_packages.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(s,indent=2,allow_nan=False)+"\n")
    print("RISK_RESULTS",json.dumps(s),flush=True)
if __name__=="__main__":main()
