"""FI-SEASON-007: compare early-warning vs near-term documented breakout.
A frozen retrospective candidate archive, not new independent NFL seasons,
not verified ESPN ownership, and not a real pickup decision.
"""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import brier_score_loss,log_loss,average_precision_score

SRC=Path("fi_season_breakout")
OUT=Path("fi_season_early_frontier")
MANIFEST=Path("data/fi_draft_research/season-breakout-run-50362758316-1.json")
DIGESTS={
 "summary.json":"ca84103c7abea7b8c8880cec44c11f43abc3385067399c6b4c957cd30b27963d",
 "candidate_features_and_labels.csv":"8ed1932877b456a4bc2c567fb93631611a8ccb9e7525b41e38c7d08579599e67",
 "walk_forward_predictions.csv":"6a2ea2c2cd01eb997e8268b66afd32dab3d534a7a0bc0c3fadc34b38f00e9e25",
 "alerts.csv":"25ce54198a37e4ab584637372d657b7438aa6e1a6a0b94c767c81a3c1b63495d"}
KEY=["format","season","week","pid"]
POS=["position"]
START={"RB":12.,"WR":12.,"TE":10.}
BASE=["rb","te","ppr2","ppr4","last_points","max2"]
AVAIL=BASE+["history4","recent2","gap","team_known","games3","dated_out","dated_report"]
ROLE=AVAIL+["carry2","target2","opp4","opp_change","opp_floor","snap2","snap_change","snap_known2","snap_known_old"]
TARGETS=["early","immediate"]
SETS={"recent":BASE,"availability":AVAIL,"role":ROLE}
HIST=["recent_model","availability_model","role_model","prior_rate","recent_points","opportunity"]
GATES={"early_role":(.025,.05,.10),"immediate_role":(.10,.20,.30),"role_model":(.20,.30,.40)}
RANKS=["recent_points","opportunity","availability_model","role_model","early_recent","early_availability","early_role","early_blend","immediate_recent","immediate_availability","immediate_role"]
COOLDOWN=3
TEST=range(2021,2025)
BINS={"early":[0,.01,.025,.05,.10,.20,1.000001],"immediate":[0,.025,.05,.10,.20,.30,.5,1.000001]}
SEED=20261218

def clean(x):
    if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [clean(v) for v in x]
    if isinstance(x,np.generic):return clean(x.item())
    if isinstance(x,float) and not np.isfinite(x):return None
    return x

def read_verified():
    for name,digest in DIGESTS.items():
        if hashlib.sha256((SRC/name).read_bytes()).hexdigest()!=digest:raise ValueError("Frozen artifact receipt mismatch: "+name)
    m=json.loads((SRC/"summary.json").read_text())
    if MANIFEST.exists() and json.loads(MANIFEST.read_text())!=m:raise ValueError("Committed aggregate differs")
    f=pd.read_csv(SRC/"candidate_features_and_labels.csv",dtype={"pid":str})
    q=pd.read_csv(SRC/"walk_forward_predictions.csv",dtype={"pid":str})
    assert len(f)==m["candidate_rows"]==20515 and len(q)==m["test_rows"]==11912
    assert not f.duplicated(KEY).any() and not q.duplicated(KEY).any()
    assert f.latest_week.lt(f.week).all() and f.week.between(5,12).all()
    assert np.isfinite(f[ROLE].to_numpy()).all()
    # Verify archived test rows & all feature/label columns match exactly.
    x=f[f.season.ge(2021)].sort_values(KEY).reset_index(drop=True)
    y=q.sort_values(KEY).reset_index(drop=True)
    pd.testing.assert_frame_equal(x,y[x.columns],check_dtype=False,rtol=1e-12,atol=1e-12)
    return f,q,m

def label(f):
    # Target definitions are predeclared and independently derived from actuals.
    f=f.copy()
    arr=f[["actual0","actual1","actual2"]].to_numpy(float)
    known=np.isfinite(arr)
    hit=known&(arr>=f.position.map(START).to_numpy()[:,None])
    potential=hit|~known
    documented=hit.sum(1)>=2
    assert np.array_equal(documented,f.documented.to_numpy(bool))
    assert np.array_equal((~documented)&(potential.sum(1)>=2),f.unresolved.to_numpy(bool))
    # "Confirmed early": actual W is recorded below the threshold, BOTH W+1,W+2 hit.
    # Unknown W never counts as confirmed early.
    early=known[:,0]&~hit[:,0]&hit[:,1]&hit[:,2]
    broad=~hit[:,0]&hit[:,1]&hit[:,2]
    immediate=hit[:,0]&(hit[:,1]|hit[:,2])
    assert np.array_equal(broad|immediate,documented)
    assert not np.any(early&immediate)
    f["early"]=early.astype(int);f["early_broad"]=broad.astype(int)
    f["immediate"]=immediate.astype(int);f["early_timing_unknown"]=(broad&~early).astype(int)
    f["early_unresolved"]=(~early&~hit[:,0]&potential[:,1]&potential[:,2]).astype(int)
    f["immediate_unresolved"]=(~immediate&potential[:,0]&(potential[:,1]|potential[:,2])).astype(int)
    return f

def fit(f,arch):
    rows=[];receipt=[]
    for fmt,g in f.groupby("format"):
        for yr in TEST:
            tr=g[g.season.lt(yr)]
            te=g[g.season.eq(yr)][KEY+POS+ROLE+["opportunity"]].copy()
            assert len(tr)>0 and tr.season.max()<yr
            for target in TARGETS:
                for setid,cols in SETS.items():
                    name=target+"_"+setid
                    assert tr[target].nunique()==2
                    model=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=2000,random_state=0))
                    model.fit(tr[cols],tr[target]);te[name]=model.predict_proba(te[cols])[:,1]
                receipt.append(dict(format=fmt,test_season=yr,training_seasons=sorted(tr.season.unique()),target=target,train_rows=len(tr),train_hits=int(tr[target].sum()),test_rows=len(te)))
            rows.append(te[KEY+POS+[t+"_"+m for t in TARGETS for m in SETS]])
    pred=pd.concat(rows,ignore_index=True).merge(arch[KEY+HIST],on=KEY,validate="one_to_one")
    # Scale-free, predetermined equal rank blend, no fitting on the held-out season.
    group=pred.groupby(["format","season","week","position"])
    pred["early_blend"]=.5*group.early_role.rank(pct=True,method="average")+.5*group.opportunity.rank(pct=True,method="average")
    assert len(pred)==11912 and pred[KEY].notna().all().all()
    return pred,receipt

def select(pred,method,k=1,gate=None):
    # Deliberately take only pre-outcome scores and keys. No outcome argument.
    x=pred[KEY+POS+[method]].copy();rows=[]
    for (fmt,y),season in x.groupby(["format","season"]):
        last={}
        for (week,pos),g in season.groupby(["week","position"],sort=True):
            q=g[[week-last.get(p,-100)>=COOLDOWN for p in g.pid]]
            if gate is not None:q=q[q[method].ge(gate)]
            q=q.sort_values([method,"pid"],ascending=[False,True]).head(k)
            for r in q.to_dict("records"):
                last[r["pid"]]=week
                rows.append({**r,"method":method,"capacity":k,"gate":gate,"score":r.pop(method)})
    return pd.DataFrame(rows,columns=KEY+POS+["method","capacity","gate","score"])

def grade_alerts(pred,labelled):
    led=[];result=[];yearly=[]
    for method in RANKS:
        policies=[(1,None),(2,None)]+[(1,t) for t in GATES.get(method,())]
        for k,gate in policies:
            picks=select(pred,method,k,gate)
            policy=f"{method}_k{k}"+("_p"+str(gate) if gate is not None else "")
            picks["policy"]=policy
            led.append(picks)
            scored=picks.merge(labelled[KEY+["early","early_broad","early_timing_unknown","early_unresolved","immediate","immediate_unresolved","documented","unresolved","first_hit","second_hit"]],on=KEY,validate="many_to_one")
            for fmt,pool in labelled[labelled.season.ge(2021)].groupby("format"):
                q=scored[scored.format.eq(fmt)]
                def report(h,pp):
                    groups=pp[["season","week","position"]].drop_duplicates().shape[0]
                    def evkeys(g):
                        return set(zip(g.season,g.pid,g.first_hit,g.second_hit))
                    valid=pp[pp.documented.eq(1)]
                    early_valid=pp[pp.early.eq(1)]
                    return dict(alerts=len(h),available_slots=groups*k,slot_coverage=len(h)/(groups*k),
                     documented_hits=int(h.documented.sum()),documented_precision=float(h.documented.mean()),
                     early_confirmed=int(h.early.sum()),early_precision=float(h.early.mean()),
                     early_broad=int(h.early_broad.sum()),early_timing_unknown=int(h.early_timing_unknown.sum()),
                     early_unresolved=int(h.early_unresolved.sum()),immediate_hits=int(h.immediate.sum()),
                     immediate_precision=float(h.immediate.mean()),immediate_unresolved=int(h.immediate_unresolved.sum()),
                     unresolved_any=int(h.unresolved.sum()),
                     early_eligible_events=len(evkeys(early_valid)),early_captured_events=len(evkeys(h[h.early.eq(1)])),
                     any_eligible_events=len(evkeys(valid)),any_captured_events=len(evkeys(h[h.documented.eq(1)])))
                base=dict(format=fmt,policy=policy,method=method,capacity=k,gate=gate)
                result.append({**base,**report(q,pool)})
                for year,h in pool.groupby("season"):
                    yearly.append({**base,"season":year,**report(q[q.season.eq(year)],h)})
    return pd.concat(led,ignore_index=True),result,yearly

def metrics(pred,labels):
    f=pred.merge(labels[KEY+TARGETS+["documented","early_unresolved","immediate_unresolved","unresolved"]],on=KEY,validate="one_to_one")
    result=[];cal=[];blocks=[]
    rng=np.random.default_rng(SEED)
    for fmt,g in f.groupby("format"):
        for t in TARGETS:
            for setid in SETS:
                m=t+"_"+setid
                for scope,q in [("all",g),("resolved",g[g[t+"_unresolved"].eq(0)]),*[(str(y),h) for y,h in g.groupby("season")]]:
                    y=q[t].to_numpy(int);p=q[m].to_numpy(float)
                    result.append(dict(format=fmt,target=t,model=m,scope=scope,n=len(y),hits=int(y.sum()),rate=float(y.mean()),mean_prediction=float(p.mean()),brier=float(brier_score_loss(y,p)),logloss=float(log_loss(y,p,labels=[0,1])),ap=float(average_precision_score(y,p)) if y.sum() else None))
                bins=pd.cut(g[m],BINS[t],right=False,include_lowest=True)
                for b,q in g.groupby(bins,observed=True):
                    cal.append(dict(format=fmt,target=t,model=m,bin=str(b),n=len(q),predicted=float(q[m].mean()),observed=float(q[t].mean())))
            # Pair losses on the exact same candidates; negative = role better.
            for base in [t+"_recent",t+"_availability"]:
                q=g[["season","pid"]].copy()
                q["delta"]=(g[t+"_role"]-g[t])**2-(g[base]-g[t])**2
                for dim in ["season","pid"]:
                    stat=q.groupby(dim).delta.agg(["sum","size"])
                    n=len(stat);total=stat["sum"].to_numpy();count=stat["size"].to_numpy()
                    draws=rng.integers(0,n,size=(2000,n))
                    dist=total[draws].sum(axis=1)/count[draws].sum(axis=1)
                    blocks.append(dict(format=fmt,target=t,contrast=t+"_role-"+base,block=dim,blocks=n,mean=float(q.delta.mean()),p05=float(np.quantile(dist,.05)),p95=float(np.quantile(dist,.95)),
                                       note="Descriptive separate cluster-resampling sensitivity, not formal joint-cluster confidence interval; four test seasons."))
    return result,cal,blocks

def stage_followup(pred,labelled):
    # Frozen two-stage policies: top opportunity watch now, revisit only if present next checkpoint.
    # No retroactive selection of successes. Each confirmed row remains research-only.
    watch=select(pred,"opportunity",1)
    follow=pred[KEY+["immediate_role","role_model"]].copy()
    follow=follow.rename(columns={"week":"next_week","immediate_role":"next_immediate_probability","role_model":"next_any_probability"})
    q=watch.assign(next_week=watch.week+1).merge(follow,on=["format","season","next_week","pid"],how="left",validate="many_to_one")
    # Week 12 cannot be followed inside the archive, do not label as missed.
    q=q[q.week.lt(12)].copy()
    q["still_eligible"]=q.next_immediate_probability.notna()
    q=q.merge(labelled[KEY+["early","early_broad","documented","early_unresolved"]],on=KEY,validate="one_to_one")
    out=[]
    for fmt,h in q.groupby("format"):
        for thresh in [.10,.20,.30]:
            confirmed=h[h.next_immediate_probability.ge(thresh)]
            out.append(dict(format=fmt,threshold=thresh,watch_alerts=len(h),eligible_next_week=int(h.still_eligible.sum()),confirmed=len(confirmed),
             watch_early=int(h.early.sum()),confirmed_early=int(confirmed.early.sum()),confirmed_early_precision=float(confirmed.early.mean()),
             early_not_confirmed=int(h.early.sum()-confirmed.early.sum()),note="Original watch-window outcome, after one week delay; next eligibility and score are from next recorded cutoff. Not a demonstrated roster benefit."))
    return out

def test():
    arr=pd.DataFrame({"position":["RB"]*5,"actual0":[3,np.nan,12,3,3],"actual1":[12,12,12,12,np.nan],"actual2":[13,13,2,np.nan,np.nan],"documented":[1,1,1,0,0],"unresolved":[0,0,0,1,1]})
    v=label(arr)
    assert v.early.tolist()==[1,0,0,0,0] and v.immediate.tolist()==[0,0,1,0,0]
    assert v.early_broad.tolist()==[1,1,0,0,0] and v.early_unresolved.tolist()==[0,1,0,1,1]
    p=pd.DataFrame([dict(format="8",season=2021,week=w,pid=i,position="RB",role_model=score,documented=0) for w in range(5,9) for i,score in [("a",.5),("b",.2)]])
    a=select(p,"role_model",1)
    assert a.pid.tolist()==["a","b","a"]
    b=select(p.assign(documented=1),"role_model",1)
    pd.testing.assert_frame_equal(a,b)
    assert select(p,"role_model",1,.6).empty
    print("EARLY_LABEL_COOLDOWN_ABSTENTION_TESTS_PASS",flush=True)

def main():
    test();OUT.mkdir(exist_ok=True)
    f,arch,manifest=read_verified();f=label(f)
    pred,fits=fit(f,arch)
    # Reproduce old selections before evaluating new methods.
    prev=pd.read_csv(SRC/"alerts.csv",dtype={"pid":str})
    for m in ["recent_model","availability_model","role_model","recent_points","opportunity"]:
        old=prev[prev.method.eq(m)][KEY].sort_values(KEY).reset_index(drop=True)
        new=select(pred,m)[KEY].sort_values(KEY).reset_index(drop=True)
        pd.testing.assert_frame_equal(old,new)
    print("FROZEN_ALERTS_EXACT_REPLAY_PASS",flush=True)
    # Save score-only prediction and decision ledgers, distinct from grading.
    pred.to_csv(OUT/"retrospective_scores.csv",index=False)
    led,alerts,annual=grade_alerts(pred,f)
    led.to_csv(OUT/"retrospective_alerts.csv",index=False)
    measured,cal,blocks=metrics(pred,f)
    follow=stage_followup(pred,f)
    scope=f[f.season.ge(2021)]
    counts=scope.groupby("format")[["early","early_broad","early_timing_unknown","early_unresolved","immediate","immediate_unresolved","documented","unresolved"]].sum().reset_index().to_dict("records")
    report=clean(dict(experiment="FI-SEASON-007",status="EXPLORATORY_REPLAY",source_run=50362758316,source_digests=DIGESTS,tests_passed=True,
      candidate_rows=len(f),test_rows=len(pred),unique_test_player_weeks=len(pred.drop_duplicates(["season","week","pid"])),counts=counts,fit_receipts=fits,
      alerts=alerts,annual_alerts=annual,metrics=measured,calibration=cal,blocked_sensitivity=blocks,watch_followup=follow,
      limits=["Frozen FI-SEASON-006 synthetic market and historical development seasons; no new prospective or independently hidden data. Previous acquisition study simulated static opponents, no ownership or competing waivers.",
        "Confirmed early target specifically requires recorded below-threshold W and qualifying W+1/W+2; old broad definition includes missing W. Separate immediate target requires W and >=1 subsequent qualifying week. Targets describe documented outcomes, missingness ambiguity explicitly flagged.",
        "Fixed logistic models trained only on earlier seasons; exact replay of old score-ranked alerts. Equal capacity K=1/2 per position/week and common 3-week player cooldown; gates abstain, lower counts not equal budget, no tuning to test outcomes in code.",
        "Resampling seasons and players separately is a descriptive sensitivity; four historical test seasons, overlapping horizons and format duplication, not independent confidence or guarantee.",
        "Two-stage watch follow-up observes next cutoff only, excludes week 12; candidate disappearance can be caused by role/spike/ownership filters, not necessarily injury. No value-over-replacement, FAAB, trade, league competition or ESPN superiority; no live recommendations."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("FRONTIER_COMPLETE",len(pred),len(led),flush=True)
    print(json.dumps(counts),flush=True)
if __name__=="__main__":main()
