"""FI-EDGE-007: incremental Scare Index value at draft and waiver decisions.
Fixed same-price/same-capacity comparison; reused development years, not live
ownership or evidence of a production advantage. Historical source cutoffs.
"""
from pathlib import Path
import argparse, hashlib, json, os
import numpy as np
import pandas as pd
import fi_draft_upside as draft
import fi_breakout_frontier as frontier
import fi_scare_level as scare
from sklearn.metrics import brier_score_loss, average_precision_score

EVAL=range(2022,2026)
TRAIN_START=2019
FEATURES=["scare_index","scare_major","scare_repeat","scare_exposure","scare_unknown"]
# Pre-season gate uses the preceding completed season as 'current' for counts.
# For weekly decisions use current season games up to prior week.
# Same thresholds and weights as Scare-001, but prior learned ONLY from seasons
# preceding the feature year, rather than using 2018-20 to train 2019 rows.
HISTORY_SHA="d665fbca24c1c38ae66579efdbbb77034b640cec697a041023c81c373d3caac1"
PANEL_SHA="4d3d4c755cb29d4e1c7bd1fde2493c9d7ff6be95ca04b653454499fde4dffa10"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cleaned(x):return frontier.cleanjson(x)
def get_prior(z,y,p):
    q=z[z.season.lt(y)&z.pos.eq(p)]
    assert len(q)>0
    return scare.rates(q,scare.THRESH[p])
def calc(g,y,w,p,prior):
    # Hard cutoffs, no future scores allowed even if caller supplies them.
    g=g[(g.season<y)|((g.season==y)&(g.week<w))]
    if g.empty:
        return dict(scare_index=np.nan,scare_major=np.nan,scare_repeat=0,scare_exposure=0,scare_unknown=0)
    g=g.sort_values(["season","week"])
    t=scare.THRESH[p]
    lo,hi,index,upper=scare.estimate(g,y,t,prior)
    gateyear=y-1 if w==1 else y
    hits=g.ppr.ge(t[1]);recent=g.season.ge(gateyear-1)
    repeat=int((hits&g.season.eq(gateyear)).sum()>=4 or
               (hits.sum()>=6 and g[hits].season.nunique()>=2 and (hits&recent).sum()>=2))
    return dict(scare_index=index,scare_major=lo[1],scare_repeat=repeat,scare_exposure=len(g),scare_unknown=int(g.ppr.isna().sum()))
def attach(frame,z,weekly):
    groups=dict(tuple(z.groupby("pid",sort=False)))
    priors={(y,p):get_prior(z,y,p) for y in sorted(frame.season.unique()) for p in scare.THRESH}
    empty=z.iloc[:0]
    out=[]
    for r in frame.itertuples():
        p=r.position;w=int(r.week) if weekly else 1;g=groups.get(r.pid,empty)
        f=calc(g,int(r.season),w,p,priors[(r.season,p)])
        out.append(f)
    return pd.concat([frame.reset_index(drop=True),pd.DataFrame(out)],axis=1)
def draft_fit(frame,labels):
    f=frame.merge(labels,on=draft.KEY,validate="one_to_one")
    # Same eligible late picks/outcomes/features as existing draft study.
    f=f[f.late].copy()
    fields={"market":draft.MARKET,"role_spike":draft.MARKET+draft.ROLE+draft.SPIKE,
            "role_spike_scare":draft.MARKET+draft.ROLE+draft.SPIKE+FEATURES}
    output=[]
    for year in EVAL:
        for p in draft.POS:
            tr=f[f.season.lt(year)&f.position.eq(p)&f.draft_value.notna()]
            te=f[f.season.eq(year)&f.position.eq(p)].copy()
            assert tr.season.max()<year and len(tr)>10 and len(te)>0
            te["adp_order"]=-te.adp
            for m,cols in fields.items():te[m]=draft.fit(tr,te,"draft_value",cols)
            output.append(te)
    return pd.concat(output,ignore_index=True)
def draft_eval(scored):
    res=[];picks=[]
    for width in (24,12):
        x=scored.assign(bucket=np.floor((scored.adp-1)/width).astype(int));keys=["season","position","bucket"]
        x=x[x.groupby(keys).player_id.transform("size").ge(2)]
        chosen={}
        for m in ["adp_order","market","role_spike","role_spike_scare"]:
            q=x.sort_values(keys+[m,"adp","player_id"],ascending=[1,1,1,0,1,1]).drop_duplicates(keys)
            chosen[m]=q;picks.append(q.assign(policy=m,width=width))
        a=chosen["role_spike_scare"];b=chosen["role_spike"]
        pair=a.merge(b,on=keys,suffixes=("","_base"),validate="one_to_one")
        for scope,zz in [("2022-24",pair[pair.season.lt(2025)]),("2025",pair[pair.season.eq(2025)]),("all",pair)]:
            for pos,q in [("ALL",zz),*list(zz.groupby("position"))]:
                ok=q.draft_value.notna()&q.draft_value_base.notna();r=q[ok]
                res.append(dict(width=width,scope=scope,position=pos,slots=len(q),paired=len(r),
                    changed=int(q.player_id.ne(q.player_id_base).sum()),base_hits=int(r.draft_value_base.sum()),scare_hits=int(r.draft_value.sum()),
                    base_points=float(r.season_ppr_base.mean()),scare_points=float(r.season_ppr.mean()),
                    delta=float((r.season_ppr-r.season_ppr_base).mean()),
                    base_repeat30=int(r.repeat30_base.sum()),scare_repeat30=int(r.repeat30.sum()),
                    gains=int((r.draft_value>r.draft_value_base).sum()),losses=int((r.draft_value<r.draft_value_base).sum())))
    return res,pd.concat(picks,ignore_index=True)
def common_market(picks):
    out=[]
    for width in (24,12):
        for scope,g in [("2022-24",picks[picks.season.lt(2025)]),("2025",picks[picks.season.eq(2025)]),("all",picks)]:
            q=g[g.width.eq(width)];keys=["season","position","bucket"]
            hits=q.pivot(index=keys,columns="policy",values="draft_value").dropna()
            points=q.pivot(index=keys,columns="policy",values="season_ppr").loc[hits.index]
            out.append(dict(width=width,scope=scope,n=len(hits),hits=hits.sum().astype(int).to_dict(),mean_points=points.mean().to_dict()))
    return out

def metrics(g,target,methods):
    q=g[g[target].notna()]
    return {m:dict(n=len(q),hits=int(q[target].sum()),brier=float(brier_score_loss(q[target],q[m])),
           ap=float(average_precision_score(q[target],q[m]))) for m in methods}
def waiver_fit(f):
    fields={"market_recent":frontier.MARKET,"role":frontier.ROLE,"role_scare":frontier.ROLE+FEATURES}
    out=[]
    for year in EVAL:
        tr=f[f.season.lt(year)];te=f[f.season.eq(year)].copy()
        assert tr.season.max()<year and tr.documented.nunique()==2 and te.max_source_week.lt(te.week).all()
        for m,cols in fields.items():
            est=frontier.estimator();est.fit(tr[cols],tr.documented);te[m]=est.predict_proba(te[cols])[:,1]
        out.append(te)
    return pd.concat(out,ignore_index=True)
def waiver_eval(f):
    picks=pd.concat([frontier.shortlist(f,m) for m in ["market_recent","role","role_scare"]])
    results=[]
    for scope,z in [("2022-24",picks[picks.season.lt(2025)]),("2025",picks[picks.season.eq(2025)]),("all",picks)]:
        for pos,q in [("ALL",z),*list(z.groupby("position"))]:
            for m,g in q.groupby("policy"):
                x=frontier.alert_grade(g)
                # Distinguish documented success, unresolved, strict early.
                results.append(dict(scope=scope,position=pos,policy=m,**x))
    return results,picks
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_edge_scare_increment");a=ap.parse_args()
    root=Path(a.source).resolve();out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
    hist=root/"fi_scare_level/player-history.csv.gz";panel=root/"fi_breakout_frontier/panel.csv.gz"
    assert sha(hist)==HISTORY_SHA and sha(panel)==PANEL_SHA
    z=pd.read_csv(hist);z=z[z.season.lt(2026)].copy()
    assert not z.duplicated(["season","week","pid"]).any()
    draft_rows,dh,source=draft.load_inputs(root)
    df=draft.features(draft_rows,dh);df=df[df.season.ge(TRAIN_START)].copy()
    dg=draft.grade(draft_rows,dh)
    df=attach(df,z,False)
    # Future mutation test on both draft boundary and weekly boundary.
    for y,w in [(2023,1),(2025,8)]:
        p="00-0036322";g=z[z.pid.eq(p)].copy()
        if g.empty:g=z[z.pid.eq(z.pid.iloc[0])].copy()
        g2=g.copy();g2.loc[(g2.season>y)|((g2.season==y)&(g2.week>=w)),"ppr"]=99999.
        prior=get_prior(z,y,"QB")
        n=calc(g,y,w,"QB",prior);m=calc(g2,y,w,"QB",prior)
        assert n.keys()==m.keys() and n["scare_exposure"]>0
        np.testing.assert_allclose(list(n.values()),list(m.values()),equal_nan=True)
    ds=draft_fit(df,dg);dr,dp=draft_eval(ds)
    panel=pd.read_csv(panel);panel=panel[panel.cohort.eq("emerging")&panel.season.ge(TRAIN_START)].copy()
    assert panel.max_source_week.lt(panel.week).all()
    wf=attach(panel,z,True);ws=waiver_fit(wf);wr,wp=waiver_eval(ws)
    summary=dict(experiment="FI-EDGE-007",status="DEVELOPMENT_NO_PROMOTION",
        sources={"scare_history_sha":HISTORY_SHA,"frontier_panel_sha":PANEL_SHA,"draft_receipts":source},
        rules={"train_start":TRAIN_START,"eval":list(EVAL),"draft_bands":[24,12],"waiver_k_per_position":frontier.K,
               "cooldown":frontier.COOLDOWN,"added_features":FEATURES,"future_mutation_pass":True},
        draft_n=len(ds),waiver_n=len(ws),
        draft_metrics={scope:metrics(q,"draft_value",["market","role_spike","role_spike_scare"]) for scope,q in [("2022-24",ds[ds.season.lt(2025)]),("2025",ds[ds.season.eq(2025)])]},
        draft_matched=dr,draft_common_market=common_market(dp),waiver_metrics={scope:metrics(q,"documented",["market_recent","role","role_scare"]) for scope,q in [("2022-24",ws[ws.season.lt(2025)]),("2025",ws[ws.season.eq(2025)])]},
        waiver_shortlist=wr,
        limitations=["2022-25 reused development period, no fresh holdout","draft late-pick cohort, archived ADP, historical points coverage; no 2026 ADP",
        "waiver emerging RB/WR/TE only, low prior production proxy not ownership; unresolved recorded outcomes retained as not documented",
        "historical scare archive begins in 2018, no career completeness claim","Scare scores are conditional on playing, not availability probabilities"])
    (out/"summary.json").write_text(json.dumps(cleaned(summary),indent=2,allow_nan=False)+"\n")
    for name,table in [("draft-scored",ds),("draft-picks",dp),("waiver-scored",ws),("waiver-picks",wp)]:
        table.to_csv(out/(name+".csv.gz"),index=False,compression={"method":"gzip","mtime":0},float_format="%.8f")
    print(json.dumps(cleaned({"draft_n":len(ds),"waiver_n":len(ws),"draft_metrics":summary["draft_metrics"],
        "draft_matched":[q for q in dr if q["position"]=="ALL"],"waiver_metrics":summary["waiver_metrics"],
        "waiver_shortlist":[q for q in wr if q["position"]=="ALL"]}),indent=2),flush=True)
if __name__=="__main__":main()
