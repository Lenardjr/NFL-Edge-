"""FI-EDGE-002: frozen-pool, prior-only same-position opportunity transfer.
Not evidence of an actual injury, historical league ownership, or live recommendation.
"""
import argparse, json, os
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
import fi_breakout_frontier as f

KEY=["season","week","pid"]
EXTRA=["room_history","leader_known","leader_prior","leader_observed_drop","leader_missing_games",
       "leader_moved","observed_vacancy","missing_vacancy","own_team_gain","own_team_share_gain",
       "captured_fraction","room_other_qualified","recorded_room_change"]
RULES={"established_opp":8.,"drop_fraction":.40,"drop_abs":3.,"candidate_gain":3.}
MODELS={"market_recent":f.MARKET,"role":f.ROLE,"transfer":f.ROLE+EXTRA}
def prior_index(z):
    room=defaultdict(dict);where=defaultdict(dict)
    for r in z.itertuples(index=False):
        room[(r.week,r.team,r.position)][r.pid]=(r.opp,r.share,r.player_display_name)
        where[r.pid][r.week]=r.team
    return room,where

def feature_window(index,game,decision):
    room,where=index
    w=int(decision.week);t=decision.team;pos=decision.position;p=decision.pid
    cutoff=pd.Timestamp(decision.cutoff)
    weeks=sorted(j for (j,tm),k in game.items() if tm==t and j<w and k+pd.Timedelta(hours=6)<=cutoff)[-4:]
    vals={k:np.nan for k in EXTRA};vals.update(room_history=int(len(weeks)==4),leader_id=None,leader_name=None,event="insufficient",transfer_source_week=np.nan)
    if len(weeks)!=4:return vals
    a,b=weeks[:2],weeks[2:];old=[room.get((j,t,pos),{}) for j in a];recent=[room.get((j,t,pos),{}) for j in b]
    vals["transfer_source_week"]=max(weeks)
    def pair(rooms,k=0):
        return {p0:(rooms[0][p0][k]+rooms[1][p0][k])/2 for p0 in rooms[0].keys()&rooms[1].keys() if all(np.isfinite(r[p0][k]) for r in rooms)}
    prior=pair(old);cur=pair(recent);gain=cur.get(p,np.nan)-prior.get(p,np.nan)
    share=pair(recent,1).get(p,np.nan)-pair(old,1).get(p,np.nan)
    room_change=np.mean([sum(x[0] for x in r.values()) for r in recent])-np.mean([sum(x[0] for x in r.values()) for r in old]) if all(old+recent) else np.nan
    quals=sorted([(v,k) for k,v in prior.items() if k!=p and v>=RULES["established_opp"]],key=lambda x:(-x[0],x[1]))
    vals.update(leader_known=int(bool(quals)),own_team_gain=gain,own_team_share_gain=share,
                room_other_qualified=len(quals),recorded_room_change=room_change,event="no established peer")
    if not quals:return vals
    lead,lp=quals[0];n=sum(lp in r for r in recent);moved=int(any(where[lp].get(j) not in (None,t) for j in b))
    # No record means missing evidence, never measured zero usage.
    drop=lead-cur.get(lp,np.nan)
    observed=int(n==2 and np.isfinite(drop) and drop>=RULES["drop_abs"] and drop/lead>=RULES["drop_fraction"])
    missing=int(n<2 and not moved)
    vals.update(leader_id=lp,leader_name=old[1][lp][2],
                leader_prior=lead,leader_observed_drop=drop,leader_missing_games=2-n,leader_moved=moved,
                observed_vacancy=observed,missing_vacancy=missing,
                captured_fraction=max(0.,gain)/drop if observed and np.isfinite(gain) else np.nan,
                event="moved" if moved else ("observed decline" if observed else ("missing record" if missing else "stable/other")))
    if observed and gain>=RULES["candidate_gain"]:vals["event"]="observed decline + candidate gain"
    return vals

def year_features(raw,y,schedule,panel):
    z=f.prepare(raw);game,_=f.v2.kickoff_index(schedule,y)
    result=[]
    for w,group in panel.groupby("week"):
        past=prior_index(z[z.week.lt(w)])
        rows=[{**{k:getattr(r,k) for k in KEY},**feature_window(past,game,r)} for r in group.itertuples(index=False)]
        if w==8:
            mutated=z.copy();mutated.loc[mutated.week.ge(w),"opp"]=999999.
            mutated.loc[mutated.week.ge(w),"team"]="FAKE"
            mi=prior_index(mutated[mutated.week.lt(w)])
            test=[{**{k:getattr(r,k) for k in KEY},**feature_window(mi,game,r)} for r in group.itertuples(index=False)]
            pd.testing.assert_frame_equal(pd.DataFrame(rows),pd.DataFrame(test))
        result.extend(rows)
    return pd.DataFrame(result)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_opportunity_transfer");args=ap.parse_args()
    root=Path(args.source).resolve();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(root)
    base=Path("fi_breakout_frontier");rec=json.loads((base/"summary.json").read_text())
    assert rec["experiment"]=="FI-EDGE-001" and rec["mutation_pass"]
    for k in ["panel.csv.gz","scored.csv.gz"]:assert f.sha(base/k)==rec["file_sha"][k]
    panel=pd.read_csv(base/"panel.csv.gz");oldscore=pd.read_csv(base/"scored.csv.gz")
    assert len(panel)==11958 and len(oldscore)==7645 and not panel.duplicated(KEY).any()
    panel=panel[panel.cohort.eq("emerging")].copy()
    src=Path("fi_draft_research");manifest=json.loads((src/"summary.json").read_text())
    assert f.sha(src/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert f.sha(Path("fi_draft_expanded/summary.json"))=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
    assert f.sha(src/"schedule.csv")==manifest["receipts"]["schedule.csv"]["sha256"]
    schedule=pd.read_csv(src/"schedule.csv",low_memory=False)
    parts=[]
    for y in f.YEARS:
        q=panel[panel.season.eq(y)]
        x=year_features(f.sr.load_weeks(y),y,schedule,q);parts.append(x)
        print("YEAR",y,len(x),x.event.value_counts().to_dict(),flush=True)
    frame=panel.merge(pd.concat(parts),on=KEY,validate="1:1")
    assert len(frame)==len(panel)==11651 and frame.transfer_source_week.dropna().lt(frame.loc[frame.transfer_source_week.notna(),"week"]).all()
    assert not set(sum(MODELS.values(),[]))&set(["actual0","actual1","actual2","documented","unresolved","first_hit","strict_early"])
    outputs=[];fits=[]
    for y in f.EVAL:
        tr=frame[frame.season.lt(y)];te=frame[frame.season.eq(y)].copy()
        for m,cols in MODELS.items():
            model=f.estimator();model.fit(tr[cols],tr.documented);te[m]=model.predict_proba(te[cols])[:,1]
        fits.append(dict(season=y,train_n=len(tr),train_years=sorted(tr.season.unique()),test_n=len(te)))
        outputs.append(te)
    scored=pd.concat(outputs,ignore_index=True)
    # Frozen baselines from prior experiment: exact feature set and prior-only year fits.
    comp=scored.merge(oldscore[KEY+["role","market_recent"]],on=KEY,validate="1:1",suffixes=("","_old"))
    assert len(comp)==len(scored)
    parity={m:float((comp[m]-comp[m+"_old"]).abs().max()) for m in ["role","market_recent"]}
    assert max(parity.values())<1e-6,parity
    prob=[];alerts=[];stats=[];ci=[];events=[]
    for pool,z in [("all",scored),("no_ADP",scored[scored.market_known.eq(0)])]:
        for m in MODELS:
            a=f.shortlist(z,m);a["pool"]=pool;alerts.append(a)
            for scope,h in f.scopes(a):
                for pos,q in [("ALL",h),*h.groupby("position")]:stats.append(dict(pool=pool,scope=scope,position=pos,model=m,**f.alert_grade(q)))
        for scope,h in f.scopes(z):
            for pos,q in [("ALL",h),*h.groupby("position")]:
                for m in MODELS:
                    for selection,v in [("all",q),("resolved",q[q.unresolved.eq(0)])]:
                        prob.append(dict(pool=pool,scope=scope,position=pos,model=m,selection=selection,**f.grade(v,m)))
                if pos=="ALL":
                    for ref in ("role","market_recent"):ci.append(dict(pool=pool,scope=scope,model="transfer",reference=ref,**f.bootstrap_brier(q,"transfer",ref)))
            for event,v in h.groupby("event"):
                for pos,q in [("ALL",v),*v.groupby("position")]:
                    events.append(dict(pool=pool,scope=scope,event=event,position=pos,n=len(q),hits=int(q.documented.sum()),unresolved=int(q.unresolved.sum()),rate=float(q.documented.mean())))
    alerts=pd.concat(alerts,ignore_index=True)
    for q,n in [(frame,"panel"),(scored,"scored"),(alerts,"alerts"),(pd.DataFrame(events),"events")]:
        q.to_csv(out/f"{n}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    summary=dict(experiment="FI-EDGE-002",status="EXPLORATORY_HISTORICAL_ONLY",source_experiment="FI-EDGE-001",source_sha=rec["file_sha"],rules=RULES,feature_sets=MODELS,
      fits=fits,mutation_pass=True,baseline_parity=parity,primary="transfer vs role",rows=len(frame),evaluated=len(scored),
      prob_metrics=prob,alert_metrics=stats,paired_brier=ci,events=events,file_sha={p.name:f.sha(p) for p in out.glob("*.csv.gz")})
    (out/"summary.json").write_text(json.dumps(f.cleanjson(summary),indent=2,allow_nan=False)+"\n")
    for s in stats:
        if s["scope"] in ("2021-24","2025") and s["position"]=="ALL":print("ALERT",s["pool"],s["scope"],s["model"],s["alerts"],s["hits"],s["strict_early"],s["unresolved"])
    for s in prob:
        if s["scope"] in ("2021-24","2025") and s["position"]=="ALL" and s["selection"]=="all":print("PROB",s["pool"],s["scope"],s["model"],s["brier"],s["ap"])
    print("DONE",len(frame),len(scored),parity,flush=True)
if __name__=="__main__":main()
