"""FI-SEASON-012: frozen preclaim ownership, feasibility and ranking audit.
No new acquisition policy; reuse FI-SEASON-011 forecasts and two reference
trajectories. Outcome labels joined only after audit decisions are frozen.
"""
from collections import defaultdict
from pathlib import Path
import copy,json
import numpy as np
import pandas as pd
import fi_season_league_value as lv
from fi_season_league_value import s,a,c,v2,l,aq,comp,clean,sha,group_board,inputs,update,deep_draft,adaptive_values,YEARS,DEPTHS

OUT=Path("fi_season_availability_value")
PRIOR=Path("fi_season_hidden_upside_ci")
RECEIPTS={"upside_scored.csv":"97ba325554cc5c8a52b53af4afbbd8d8d7b10d2ab557555aae4402aa307025ec",
 "focal_rosters.csv":"a7db9b1a7e50f8617f30fdc8fb1777a76303fd8122bd1f56a6f0c827e35bf995",
 "claims.csv":"8392553c9b0f98642fe2b6b7168410854192227b9d836e01fe4a81cde5f48064",
 "summary.json":"547a93a7519de60ae6eb74e5ac78c6821ce4957175a8d316c31ea01ec00dfc0d"}
ARMS=("reserve_surplus","baseline")
POSITIONS=("RB","WR","TE")
MODELS=("recent_model","role_model")
STAGES=("broad","free","actionable")
HURDLE=1.0

def legal_gains(ctx,roster,free,market):
    """Best legal one-player addition per candidate, against fixed reserve surplus."""
    if not free:return {}
    assert not set(free)&set(roster)
    orig=np.array([ctx.idx[p] for p in roster]);r=len(orig)
    candidates=np.array([ctx.idx[p] for p in sorted(free)])
    rep=np.repeat(candidates,r);drops=np.tile(np.arange(r),len(candidates))
    mat=np.tile(orig,(len(rep),1));mat[np.arange(len(rep)),drops]=rep
    gr=ctx.group[mat];counts=np.stack([(gr==j).sum(1) for j in range(len(ctx.req))],axis=1)
    ok=(counts>=ctx.req).all(1)&(counts[:,ctx.qb]<=2)&((counts-ctx.req).sum(1)-(counts[:,ctx.qb]-ctx.req[ctx.qb])>=ctx.flex)
    mat,rep,drops=mat[ok],rep[ok],drops[ok]
    if not len(mat):return {}
    gain=ctx.surplus(mat,"role",market)-ctx.surplus(orig[None,:],"role",market)[0]
    order=sorted(range(len(gain)),key=lambda i:(-round(float(gain[i]),10),ctx.ids[rep[i]],roster[drops[i]]))
    result={}
    for i in order:
        p=ctx.ids[rep[i]]
        if p not in result:result[p]=(float(gain[i]),roster[drops[i]])
    return result

def audit_state(ctx,team,focal,scored):
    """No outcome columns accepted. Frozen ownership immediately before claims."""
    assert set(scored.columns)=={"pid","position","recent_model","role_model","floor"}
    own=set(team[focal]);opp={p for i,r in enumerate(team) if i!=focal for p in r}
    assert not own&opp and len(own)+len(opp)==sum(map(len,team))
    free=ctx.eligible-own-opp
    candidate_free=free&set(scored.pid)
    market,_=ctx.market(free,"role")
    gains=legal_gains(ctx,team[focal],candidate_free,market)
    short=set(ctx.shortlist(free,set()))
    rows=[]
    for r in scored.itertuples():
        p=r.pid
        assert p in ctx.idx
        status="own" if p in own else "opponent" if p in opp else "free" if p in free else "ineligible"
        gain,drop=gains.get(p,(np.nan,""))
        rows.append(dict(pid=p,position=r.position,recent_model=r.recent_model,role_model=r.role_model,floor=r.floor,
            ownership=status,known_blocked=int(ctx.block[0,ctx.idx[p]]),shortlisted=p in short,
            legal=bool(p in gains),gain=gain,drop=drop,actionable=bool(p in gains and gain>HURDLE+1e-8)))
    return rows

def choose_alerts(g):
    """Equal top-1 capacity, no forced add, same snapshot for all rankings."""
    assert not {"documented","strict_early","unresolved"}&set(g.columns)
    rec=[]
    for pos in POSITIONS:
        q=g[g.position.eq(pos)]
        for stage in STAGES:
            h=q if stage=="broad" else q[q.ownership.eq("free")] if stage=="free" else q[q.actionable]
            for model in MODELS:
                if h.empty:
                    rec.append(dict(position=pos,stage=stage,model=model,pid="",gain=np.nan,ownership="no_alert",actionable=False))
                    continue
                x=h.sort_values([model,"pid"],ascending=[False,True]).iloc[0]
                rec.append(dict(position=pos,stage=stage,model=model,pid=x.pid,gain=x.gain,ownership=x.ownership,actionable=x.actionable))
    return rec

def test():
    lv.test()
    fmt={"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","x":"REC","y":"REC","z":"RB","o":"REC","oq":"QB","or":"RB"}
    v={"q":12.,"r":10.,"a":8.,"b":5.,"x":16.,"y":1.,"z":14.,"o":30.,"oq":11.,"or":10.}
    ctx=lv.Week(g,v,v,v,fmt,[set(),set(),set()],{"x","y","z","o"},5)
    sc=pd.DataFrame([dict(pid=p,position="WR" if g[p]=="REC" else "RB",recent_model=.3,role_model=prob,floor=15.) for p,prob in [("x",.2),("y",.1),("o",.9),("a",.7),("z",.3)]])
    t=[["q","r","a","b"],["oq","or","o"]]
    x=pd.DataFrame(audit_state(ctx,t,0,sc))
    assert x.set_index("pid").loc["o","ownership"]=="opponent"
    assert x.set_index("pid").loc["a","ownership"]=="own"
    assert x.set_index("pid").loc["x","actionable"] and not x.set_index("pid").loc["y","actionable"]
    alerts=pd.DataFrame(choose_alerts(x))
    assert alerts.query("position=='WR' and stage=='broad' and model=='role_model'").iloc[0].pid=="o"
    assert alerts.query("position=='WR' and stage=='free' and model=='role_model'").iloc[0].pid=="x"
    # The exact candidate utility/drop must agree with prior reserve policy at same hurdle.
    market,_=ctx.market({"x","y","z"},"role")
    for p,(gain,drop) in legal_gains(ctx,t[0],{"x","y","z"},market).items():
        q=ctx.propose(t[0],[p],"reserve_surplus",market)
        if gain>1+1e-8:assert len(q)==1 and q[0]["drop"]==drop and abs(q[0]["gain"]-gain)<1e-8
        else:assert not q
    print("OWNERSHIP_LEGAL_GAIN_RANKING_TESTS_PASS",flush=True)

def summarize(candidates,alerts):
    funnel=[];rank=[];event=[]
    for (fmt,arm),g in candidates.groupby(["format","reference"]):
        for label,h in [("all",g),("documented",g[g.documented.eq(1)]),("strict_early",g[g.strict_early.eq(1)])]:
            f=h[h.ownership.eq("free")];n=h[h.actionable]
            funnel.append(dict(format=fmt,reference=arm,scope=label,rows=len(h),own=int(h.ownership.eq("own").sum()),
               opponent=int(h.ownership.eq("opponent").sum()),ineligible=int(h.ownership.eq("ineligible").sum()),free=len(f),
               legal=int(f.legal.sum()),actionable=len(n),shortlisted_free=int(f.shortlisted.sum()),
               actual_focal_wins=int(h.actual_focal_win.sum()),actual_other_wins=int(h.actual_other_win.sum())))
            d=h.groupby(["season","week","pid"]).agg(free=("ownership",lambda x:bool(x.eq("free").any())),actionable=("actionable","any"),winning=("actual_focal_win","any"))
            event.append(dict(format=fmt,reference=arm,scope=label,unique_events=len(d),free_some_room=int(d.free.sum()),actionable_some_room=int(d.actionable.sum()),focal_win_some_room=int(d.winning.sum())))
    for (fmt,arm,stage,model),g in alerts.groupby(["format","reference","stage","model"]):
        for scope,h in [("all",g),*[(str(y),z) for y,z in g.groupby("season")]]:
            q=h[h.pid.ne("")]
            rank.append(dict(format=fmt,reference=arm,stage=stage,model=model,scope=scope,slots=len(h),alerts=len(q),
               free=int(q.ownership.eq("free").sum()),actionable=int(q.actionable.sum()),hits=int(q.documented.sum()),
               early=int(q.strict_early.sum()),free_hits=int(q.loc[q.ownership.eq("free"),"documented"].sum()),
               actionable_hits=int(q.loc[q.actionable,"documented"].sum()),free_early=int(q.loc[q.ownership.eq("free"),"strict_early"].sum()),
               actionable_early=int(q.loc[q.actionable,"strict_early"].sum()),unresolved=int(q.unresolved.sum()),
               actual_focal_wins=int(q.actual_focal_win.sum()),actual_other_wins=int(q.actual_other_win.sum()),
               unique_early=int(q[q.strict_early.eq(1)][["season","week","pid"]].drop_duplicates().shape[0])))
    return funnel,rank,event

def main():
    test();OUT.mkdir(exist_ok=True);l.OUT=OUT;lv.OUT=OUT
    for p,digest in RECEIPTS.items():assert sha(PRIOR/p)==digest,p
    scored=pd.read_csv(PRIOR/"upside_scored.csv",keep_default_na=False)
    assert len(scored)==5885 and not scored.duplicated(["season","week","pid"]).any()
    assert set(scored.position)==set(POSITIONS)
    labels=scored[["season","week","pid","documented","strict_early","unresolved"]].copy()
    cols=["pid","position","recent_model","role_model","floor"]
    # This map has no outcomes, and labels are not used until after all choices.
    prediction={(int(y),int(w)):g[cols].copy() for (y,w),g in scored.groupby(["season","week"])}
    priorclaims=pd.read_csv(PRIOR/"claims.csv",keep_default_na=False)
    priorclaims=priorclaims[priorclaims.policy.isin(ARMS)]
    priorrosters=pd.read_csv(PRIOR/"focal_rosters.csv",keep_default_na=False)
    priorrosters=priorrosters[priorrosters.policy.isin(ARMS)]
    claimkeys=["season","format","seat","week","policy","manager"]
    claims_ref={tuple(getattr(r,k) for k in claimkeys):r for r in priorclaims.itertuples()}
    roster_ref={(r.season,r.format,r.seat,r.week,r.policy):r for r in priorrosters.itertuples()}
    cont=json.loads(l.MANIFEST.read_text());assert cont==json.loads((l.CONT/"summary.json").read_text())
    prev=json.loads(c.PREV_MANIFEST.read_text());assert prev==json.loads((c.PREV/"summary.json").read_text())
    old=json.loads(a.ORIGINAL.read_text());assert old==json.loads((a.FROZEN/"summary.json").read_text())
    ini=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False);ini=ini[ini.week.eq(1)&ini.arm.eq("adaptive_waiver")]
    om=json.loads((s.d.OLD/"summary.json").read_text());sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv";a.verify_file(sp,om);a.verify_file(mp,om)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    rolemanifest=json.loads(c.ROLE_MANIFEST.read_text());assert rolemanifest==json.loads((c.ROLE/"summary.json").read_text())
    assert sha(c.ROLE/"trades.csv")==rolemanifest["receipts"]["trades.csv"]["sha256"]
    events,cross,_=c.trades(pd.read_csv(c.ROLE/"trades.csv",low_memory=False),master)
    z=s.d.verified_inputs();raw_by_year={y:s.load_weeks(y).sort_values(["week","player_id"]) for y in range(2018,2025)}
    fit,receipts=lv.fit_alpha(z,raw_by_year,schedule)
    records=[];selected=[];stateslog=[];nclaims=0;nroster=0;checks=0
    for y in YEARS:
        raw=raw_by_year[y]
        universe=set(raw.player_id.astype(str))|{s.key_for(r) for r in z[z.season.eq(y)].itertuples()}
        roster,clubs,snaps,inj,game,sched,dates,report=l.audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross)
        tstat=l.stat_team(raw)
        for fname,template in s.d.FORMATS.items():
          for depth in DEPTHS:
            fmt=copy.deepcopy(template);fmt["bench"]=depth;fmt_name=f"{fname}_b{depth}"
            board,keys,groups,prior=group_board(z,y,fmt)
            n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS}
            warm={};states={}
            for seat in range(n):
                rng=np.random.default_rng(np.random.SeedSequence([20261218,y,n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                draft_fn=s.full_draft if depth==2 else deep_draft
                draft,_=draft_fn(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
                room=[[keys[i] for i in t] for t in draft]
                assert len({p for r in room for p in r})==sum(map(len,room)) and all(s.signature(r,groups,fmt) for r in room)
                if depth==2:
                    expected=ini[ini.season.eq(y)&ini.format.eq(fname)&ini.seat.eq(seat+1)].iloc[0].roster.split("|")
                    assert room[seat]==expected
                checks+=1;warm[seat]=comp.initialize(room)
            weekly,rawkey=inputs(raw,fmt);history=defaultdict(list);usage=defaultdict(list)
            for w in range(1,15):
                base=s.forecasts(prior,groups,history,w);role=aq.acquisition_values(base,groups,usage)
                av=adaptive_values(base,groups,usage,fit,y,fname)
                first=min(t for (wk,_),t in game.items() if wk==w);cut=aq.waiver_cutoff(first);enabled=3<=w<=12
                if w>1:
                    last=max(t for (wk,_),t in game.items() if wk==w-1)
                    if last+pd.Timedelta(hours=6)>cut:enabled=False
                    assert last+pd.Timedelta(hours=6)<=first-l.MARGIN
                pr={k:v for k,v in roster.items() if k[0]<w};pt={k:v for k,v in tstat.items() if k[0]<w};reps={p:r for (wk,p),r in report.items() if wk==w}
                tw={p:l.eligible_team(w,p,pr,pt,game,reps.get(p),cut,events) for p in groups}
                tl={p:l.eligible_team(w,p,pr,pt,game,reps.get(p),first,events) for p in groups}
                horizon=[]
                for j in range(w,min(w+3,15)):
                    block={p for p,t in tw.items() if t is not None and (j,t) not in sched}
                    if j==w:block|={p for p,r in reps.items() if p in tw and r[1]=="out" and r[2]<cut-l.MARGIN and r[0]==tw[p]}
                    horizon.append(block)
                eligible={p for p,h in history.items() if len(h)>=2 and (h[-1][0]==w-1 or (h[-1][0]==w-2 and tw[p] is not None and (w-1,tw[p]) not in sched))}
                if w==5:
                    for seat in range(n):
                        for arm in ARMS:states[seat,arm]=copy.deepcopy(warm[seat])
                ctx=lv.Week(groups,base,role,av,fmt,horizon,eligible,w)
                priority=[(y+w+i)%n for i in range(n)]
                if w<5:
                    if enabled:
                        for seat in range(n):lv.settle_room(warm[seat],ctx,seat,"baseline",priority,True,y)
                else:
                    for seat in range(n):
                        for arm in ARMS:
                            state=states[seat,arm]
                            stamp=dict(season=y,format=fmt_name,seat=seat+1,week=w,reference=arm)
                            if enabled:
                                scored_week=prediction[y,w]
                                audit=audit_state(ctx,state["teams"],seat,scored_week)
                                choice=choose_alerts(pd.DataFrame(audit))
                                stateslog.append(dict(**stamp,cutoff=cut.isoformat(),preclaim_roster="|".join(state["teams"][seat]),free_count=len(eligible-{p for r in state["teams"] for p in r}),panel_count=len(audit)))
                            logs,_=lv.settle_room(state,ctx,seat,arm,priority,enabled,y)
                            for q in logs:
                                expected=claims_ref[y,fmt_name,seat+1,w,arm,q["manager"]]
                                for k in ["focal","style","claims","first_claim","submitted","top_contested","first_lost","moved","add","drop","rank","priority"]:
                                    assert q[k]==getattr(expected,k),(stamp,q["manager"],k,q[k],getattr(expected,k))
                                assert np.isclose(q["gain"],expected.gain,atol=1e-9,rtol=0)
                                nclaims+=1
                            own=state["teams"][seat];tm={p:tl[p] for p in own};plan=l.plan(own,groups,base,fmt,tm,game,w,reps,True)
                            expected=roster_ref[y,fmt_name,seat+1,w,arm]
                            assert "|".join(own)==expected.roster and "|".join(plan["starters"])==expected.starters
                            nroster+=1
                            if enabled:
                                focaladd=logs[seat]["add"];opponentadd={q["add"] for q in logs if not q["focal"] and q["moved"]}
                                for row in audit:
                                    records.append(dict(**stamp,**row,actual_focal_win=bool(focaladd and row["pid"]==focaladd),actual_other_win=row["pid"] in opponentadd))
                                for row in choice:
                                    selected.append(dict(**stamp,**row,actual_focal_win=bool(focaladd and row["pid"]==focaladd),actual_other_win=row["pid"] in opponentadd))
                update(w,weekly,rawkey,groups,history,usage)
            print("AVAILABILITY_VALUE_FORMAT_COMPLETE",y,fmt_name,flush=True)
    assert checks==160 and nroster==3200 and nclaims==33280
    assert len(stateslog)==2560 and len(selected)==2560*3*3*2
    print("EXACT_FROZEN_REFERENCE_REPLAY",checks,nroster,nclaims,flush=True)
    # Outcome join occurs once ALL rankings and gain estimates are final.
    df=pd.DataFrame(records).merge(labels,on=["season","week","pid"],how="left",validate="many_to_one")
    assert df.documented.notna().all()
    al=pd.DataFrame(selected).merge(labels,on=["season","week","pid"],how="left",validate="many_to_one")
    assert al.loc[al.pid.ne(""),"documented"].notna().all()
    al[["documented","strict_early","unresolved"]]=al[["documented","strict_early","unresolved"]].fillna(0).astype(int)
    assert len(df)==2*40*5885 # 40 seats across both depth/size configurations per season
    df.to_csv(OUT/"candidate_funnel.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    al.to_csv(OUT/"ranked_alerts.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    pd.DataFrame(stateslog).to_csv(OUT/"preclaim_states.csv",index=False)
    f,r,e=summarize(df,al)
    summary=clean(dict(experiment="FI-SEASON-012",status="DIAGNOSTIC_NO_POLICY_PROMOTION",tests_passed=True,
      source_receipts=RECEIPTS,draft_rooms=checks,reference_roster_checks=nroster,reference_claim_checks=nclaims,
      preclaim_states=len(stateslog),candidate_room_rows=len(df),rank_slots=len(al),funnel=f,rankings=r,unique_events=e,
      limits=["Frozen FI-SEASON-011 prior-season probability scores and synthetic reserve-surplus/baseline trajectories. No additional learned model, no alternate claims, no new realized fantasy-point comparison.",
      "Every skill-position score row mapped to preclaim owned by focal, owned by competitor, eligible unowned, or ineligible. Same legacy eligibility/forecast/horizon masks, legal roster requirements and fixed 1-point gain hurdle.",
      "Gain is fixed role forecast three-week starter utility plus 20% reserve excess over top-five positional median, best legal one-player swap, not realized points. All scored free candidates tested including outside previous shortlist, frozen replacement pool. Current blocked status recorded, future known byes in utility.",
      "Top one per NFL position per snapshot, broad/free/actionable stages per recent/role score with no forced claim. Empty alerts retained; this is a diagnostic, not a simultaneous three-claim strategy. Actual focal or opponent win denotes original reference trajectory, not counterfactual success.",
      "Labels joined after choices frozen, documented breakouts W+1/W+2, strict early W below threshold. No score-row imputation except explicit no-alert counters. Rooms share players/seasons; both references correlated. Actual league ownership, independent prospective tests, FAAB, ESPN superiority and valid draft results not established."]))
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    print("AVAILABILITY_VALUE_COMPLETE",len(df),len(al),flush=True)
if __name__=="__main__":main()
