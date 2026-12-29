"""FI-EDGE-004: prior-only retention probability and competitive drop safeguards.
Historical synthetic research only; not actual player ownership or injury status.
"""
import argparse,copy,json,os
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
import fi_breakout_frontier as f
import fi_waiver_edge_replay as prev
import fi_season_replay as s
import fi_season_acquisition as aq
import fi_season_competitive as comp
import fi_season_lineup_timing as l

YEARS=range(2018,2026); TEST=range(2021,2026); WEEKS=range(1,15); EVAL=range(5,15)
ARMS=("recent_value","opportunity_value","flat_protect","anchor_protect","learned_protect")
PROTECT=ARMS[2:]
START={"QB":18.,"RB":12.,"WR":12.,"TE":10.}
RULES={"flat_penalty":.75,"prob_multiplier":2.,"unknown_penalty":.75,"anchor_multiplier":.5,"anchor_decay":3.,
       "target_thresholds":START,"horizon":3,"objective":"format_specific_FI_EDGE_003_control"}
FEATURES=["qb","rb","te","draft_known","prior","adp_log","base","role","recent2","recent4","max4","min4","rec2","rec4",
          "rec_total","last_gap","usage2","usage_old2","scheduled_games","prior_minus_base"]
def control(fmt):return "opportunity_value" if fmt["teams"]==8 else "recent_value"

def features(groups,prior,adp,hist,usage,teamhist,game,w,y,cut):
    base=s.forecasts(prior,groups,hist,w);role=aq.acquisition_values(base,groups,usage)
    rows=[]
    for p,pos in sorted(groups.items()):
        if p.startswith("unmapped-adp:"):continue
        h=hist.get(p,[]);u=usage.get(p,[])
        assert all(x[0]<w for x in h) and all(x[0]<w for x in u)
        h2=[v for j,v in h if w-2<=j<w];h4=[v for j,v in h if w-4<=j<w]
        rank=adp.get(p,np.nan);priorval=prior.get(p,0.);club=prev.recent_team(teamhist,p,w,game)
        def avg(q):return float(np.mean(q)) if q else np.nan
        def opp(q):
            return avg([.42*v[1]+.65*v[2] if pos=="QB" else .65*v[2]+1.5*v[3] for v in q])
        rows.append(dict(season=y,week=w,pid=p,position=pos,cutoff=cut.isoformat(),
           qb=int(pos=="QB"),rb=int(pos=="RB"),te=int(pos=="TE"),draft_known=int(p in prior),
           prior=priorval,adp_log=np.log1p(rank) if np.isfinite(rank) else np.nan,
           base=base[p],role=role[p],recent2=avg(h2),recent4=avg(h4),max4=max(h4) if h4 else np.nan,
           min4=min(h4) if h4 else np.nan,rec2=len(h2),rec4=len(h4),rec_total=len(h),last_gap=w-1-h[-1][0] if h else np.nan,
           usage2=opp([v for v in u if w-2<=v[0]<w]),usage_old2=opp([v for v in u if w-4<=v[0]<w-2]),
           scheduled_games=sum((j,club) in game for j in range(w,w+3)) if club else np.nan,
           prior_minus_base=priorval-base[p],max_source_week=h[-1][0] if h else 0))
    return rows

def panel_year(raw,y,board,game,first):
    # Only preseason-listed matched IDs and already observed players enter the pool.
    groups={s.key_for(r):r.position for r in board.itertuples()}
    prior={s.key_for(r):float(r.blend)/17 for r in board.itertuples()}
    adp={s.key_for(r):float(r.adp) for r in board.itertuples()}
    hist=defaultdict(list);usage=defaultdict(list);teamhist=defaultdict(list);rows=[]
    for w in WEEKS:
        cut=aq.waiver_cutoff(first[w])
        if 5<=w<=12 and max(t for (j,_),t in game.items() if j==w-1)+pd.Timedelta(hours=6)<=cut:
            rows.extend(features(groups,prior,adp,hist,usage,teamhist,game,w,y,cut))
        for r in raw[raw.week.eq(w)].itertuples():
            p=str(r.player_id);pos=r.position
            if p not in groups:groups[p]=pos
            if groups[p]!=pos:continue
            hist[p].append((w,float(r.fantasy_points_ppr)))
            usage[p].append((w,float(r.attempts),float(r.carries),float(r.targets)))
            t=f.team(r.team)
            if t:teamhist[p].append((w,t))
    q=pd.DataFrame(rows)
    assert not q.duplicated(["season","week","pid"]).any() and q.max_source_week.lt(q.week).all()
    out={(int(r.week),str(r.player_id)):float(r.fantasy_points_ppr) for r in raw.itertuples()}
    # Outcomes attach AFTER all decision-time features were constructed.
    v=np.array([[out.get((r.week+j,r.pid),np.nan) for j in range(3)] for r in q.itertuples()])
    thresholds=q.position.map(START).to_numpy()
    hits=(v>=thresholds[:,None]).sum(1);missing=np.isnan(v).sum(1)
    q["documented"]=hits>=2;q["unresolved"]=(hits<2)&(hits+missing>=2)
    q["observed_games"]=3-missing
    for j in range(3):q[f"actual{j}"]=v[:,j]
    return q

def fit_panel(z,sched,raws,out):
    qs=[]
    for y in YEARS:
        game,first=f.v2.kickoff_index(sched,y)
        q=panel_year(raws[y],y,z[z.season.eq(y)],game,first)
        if y==2025:
            mutated=raws[y].copy()
            mutated.loc[mutated.week.ge(8),"fantasy_points_ppr"]=99999.
            mutated.loc[mutated.week.ge(8),"carries"]=99999.
            m=panel_year(mutated,y,z[z.season.eq(y)],game,first)
            cols=["season","week","pid","position","cutoff","max_source_week",*FEATURES]
            pd.testing.assert_frame_equal(q.loc[q.week.le(8),cols],m.loc[m.week.le(8),cols])
        qs.append(q)
    panel=pd.concat(qs,ignore_index=True);scores=[];fits=[];metrics=[]
    assert set(FEATURES).isdisjoint({"documented","unresolved","actual0","actual1","actual2"})
    for y in TEST:
        train=panel[panel.season.lt(y)];test=panel[panel.season.eq(y)].copy()
        assert train.season.max()<test.season.min()
        mod=f.estimator();mod.fit(train[FEATURES],train.documented)
        test["retention_prob"]=mod.predict_proba(test[FEATURES])[:,1]
        test["position_prior"]=test.position.map(train.groupby("position").documented.mean())
        fits.append(dict(year=y,train_years=sorted(train.season.unique()),n=len(train),hits=int(train.documented.sum())))
        for name,g in [("all",test),("drafted",test[test.draft_known.eq(1)]),("recent_missing",test[test.rec2.lt(2)])]:
            for model in ("retention_prob","position_prior"):
                for subset,v in [("all",g),("resolved",g[~g.unresolved])]:
                    metrics.append(dict(year=y,pool=name,model=model,subset=subset,**f.grade(v,model)))
        scores.append(test)
    scored=pd.concat(scores,ignore_index=True)
    panel.to_csv(out/"retention-panel.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    scored.to_csv(out/"retention-scored.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    print("RETENTION_PANEL",len(panel),len(scored),flush=True)
    # Only probabilities & cutoffs enter the replay.
    pmap={(y,w):{r.pid:(float(r.retention_prob),r.cutoff) for r in g.itertuples()} for (y,w),g in scored.groupby(["season","week"])}
    return pmap,metrics,fits,len(panel),len(scored)

class ProtectedWeek(comp.Week):
    def protected(self,roster,short,added,penalty,probs):
        if not short:return []
        orig=np.array([self.idx[p] for p in roster]);r=len(orig);cand=np.array([self.idx[p] for p in short])
        rep=np.repeat(cand,r);drops=np.tile(np.arange(r),len(cand))
        mat=np.tile(orig,(len(rep),1));mat[np.arange(len(rep)),drops]=rep
        gr=self.group[mat];counts=np.stack([(gr==j).sum(1) for j in range(len(self.req))],axis=1)
        legal=(counts>=self.req).all(1)&(counts[:,self.qb]<=2)&((counts-self.req).sum(1)-(counts[:,self.qb]-self.req[self.qb])>=self.flex)
        mat,rep,drops=mat[legal],rep[legal],drops[legal]
        if not len(mat):return []
        raw=self.utilities(mat,"role")-self.utilities(orig[None,:],"role")[0]
        fees=np.array([comp.DROP_COST+(comp.REVERSAL_COST if self.w-added.get(roster[d],-100)<=1 else 0.) for d in drops])
        retain=np.array([penalty[roster[d]] for d in drops])
        gain=raw-fees-retain
        rank=sorted(np.flatnonzero(gain>comp.MIN_GAIN+1e-8),key=lambda i:(-round(float(gain[i]),10),self.ids[rep[i]],roster[drops[i]]))
        found=[];seen=set()
        for i in rank:
            p=self.ids[rep[i]];d=roster[drops[i]]
            if p in seen:continue
            found.append(dict(add=p,drop=d,raw=float(raw[i]),cost=float(fees[i]),gain=float(gain[i]),bonus=0.,
                penalty=float(retain[i]),drop_probability=probs.get(d,np.nan)))
            seen.add(p)
            if len(found)==comp.MAX_CLAIMS:break
        return found

def penalties(groups,prior,base,history,probs):
    return {"flat_protect":{p:RULES["flat_penalty"] for p in groups},
       "anchor_protect":{p:RULES["anchor_multiplier"]*max(0.,prior.get(p,0.)-base[p])*RULES["anchor_decay"]/(RULES["anchor_decay"]+len(history.get(p,[]))) for p in groups},
       "learned_protect":{p:RULES["prob_multiplier"]*probs[p] if p in probs else RULES["unknown_penalty"] for p in groups}}

def transact(state,ctx,base_ctx,score,arm,focal,priority,enabled,cache,pen,probs):
    if arm not in PROTECT:
        rows=prev.transact(state,ctx,base_ctx,score,arm,focal,priority,enabled,cache)
        for x in rows:x.update(penalty=0.,drop_probability=probs.get(x["drop"],np.nan))
        return rows
    room=state["teams"];owned={p for roster in room for p in roster};assert len(owned)==sum(map(len,room))
    free=ctx.eligible-owned
    extra,signals=prev.rank_watch(free,score) if enabled else (set(),{"market_watch":set(),"role_watch":set()})
    short=ctx.shortlist(free,extra) if enabled else [];claims=[]
    for i,r in enumerate(room):
        which=arm if i==focal else "recent_value"
        recent=tuple(sorted(p for p in r if state["added"][i].get(p,-100)>=ctx.w-1))
        key=(tuple(r),tuple(short),which,(),recent)
        if key not in cache:
            if not enabled:cache[key]=[]
            elif i==focal:
                chosen=ctx if control(ctx.fmt)=="opportunity_value" else base_ctx
                cache[key]=chosen.protected(r,short,state["added"][i],pen[arm],probs)
            else:cache[key]=base_ctx.claims(r,short,"cost_watch_only",state["added"][i],set())
        claims.append(cache[key])
    result,won=comp.settle(room,claims,priority,free)
    for i,r in enumerate(result):
        assert len(r)==len(room[i]) and s.signature(r,{p:ctx.positions[ctx.group[ctx.idx[p]]] for p in r},ctx.fmt)
        if i in won:state["added"][i][won[i]["add"]]=ctx.w
    state["teams"]=result;log=[]
    for i,row in enumerate(claims):
        m=won.get(i,{})
        log.append(dict(manager=i+1,focal=i==focal,priority=priority.index(i)+1,free=len(free),scored_free=sum(p in score for p in free),
          claims=len(row),submitted="|".join(x["add"]+":"+x["drop"] for x in row),
          first_lost=bool(row and (not m or m["rank"]>1)),add=m.get("add",""),drop=m.get("drop",""),rank=m.get("rank",0),
          gain=m.get("gain",0.),raw=m.get("raw",0.),cost=m.get("cost",0.),bonus=0.,penalty=m.get("penalty",0.),
          drop_probability=probs.get(m.get("drop",""),np.nan),
          qualified_market=len(signals["market_watch"]),qualified_role=len(signals["role_watch"])))
    return log

def self_test():
    prev.self_test()
    fmt={"teams":8,"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","z":"REC","x":"RB","q2":"QB"}
    v={"q":12.,"r":10.,"a":8.,"b":5.,"z":14.,"x":15.,"q2":4.}
    ctx=ProtectedWeek(g,v,v,fmt,[set()],{"z","x","q2"},{},5)
    r=["q","r","a","b"];short=["z","x","q2"]
    a=ctx.claims(r,short,"cost_watch_only",{},set())
    b=ctx.protected(r,short,{},dict.fromkeys(g,0.),{})
    assert a==[{k:v for k,v in x.items() if k not in ("penalty","drop_probability")} for x in b]
    assert not ctx.protected(r,short,{},dict.fromkeys(g,999.),{})
    p=penalties(g,{"b":20.},v,{},{"b":.8,"a":.2})
    assert p["learned_protect"]["b"]>p["learned_protect"]["a"] and p["learned_protect"]["z"]==RULES["unknown_penalty"]
    print("RETENTION_TESTS_PASS",flush=True)

def scopes(g):return [("2021-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)]),("all",g)]
def contrasts(fmt):return [("opportunity_value","recent_value"),*[(a,control(fmt)) for a in PROTECT],("learned_protect","flat_protect"),("learned_protect","anchor_protect")]

def summarize(pairs,claims,pickups):
    metrics=[];common=[];diags=[];follow=[]
    for (tier,fmt,arm,ref),g in pairs.groupby(["tier","format","arm","reference"]):
        for scope,h in scopes(g):
            q=h[h.delta.notna()];full=q.groupby(["season","seat"]).delta.agg(["size","sum"]);full=full[full["size"].eq(len(EVAL))]
            metrics.append(dict(tier=tier,format=fmt,arm=arm,reference=ref,scope=scope,n=len(h),resolved=len(q),
               mean=float(q.delta.mean()),changed=int(h.changed.sum()),changed_resolved=int(q.changed.sum()),
               positive=int(q.delta.gt(1e-8).sum()),negative=int(q.delta.lt(-1e-8).sum()),
               by_year=q.groupby("season").delta.mean().to_dict(),complete_rooms=len(full),complete_mean=float(full["sum"].mean())))
    for (tier,fmt),g in pairs.groupby(["tier","format"]):
        for scope,h in scopes(g):
            wide=h.pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta").dropna()
            common.append(dict(tier=tier,format=fmt,scope=scope,n=len(wide),total=h[["season","seat","week"]].drop_duplicates().shape[0],
                means=[dict(arm=a,reference=b,mean=float(wide[(a,b)].mean())) for a,b in sorted(wide.columns)]))
    for (fmt,arm),g in claims[claims.focal&claims.enabled].groupby(["format","policy"]):
        for scope,h in scopes(g):
            m=h[h["rank"].gt(0)]
            diags.append(dict(format=fmt,policy=arm,scope=scope,weeks=len(h),submitted=int(h.claims.gt(0).sum()),
               moves=len(m),lost_first=int(h.first_lost.sum()),mean_penalty=float(m.penalty.mean()),mean_drop_probability=float(m.drop_probability.mean())))
    for (fmt,arm),g in pickups.groupby(["format","policy"]):
        for scope,h in scopes(g):
            follow.append(dict(format=fmt,policy=arm,scope=scope,moves=len(h),drop_documented=int(h.drop_documented.sum()),
                drop_unresolved=int(h.drop_unresolved.sum()),add_documented=int(h.add_documented.sum()),add_unresolved=int(h.add_unresolved.sum()),
                opponent_started_drop=int(h.opponent_started_drop.gt(0).sum()),opponent_drop_known_points=float(h.opponent_drop_known_points.sum()),
                add_started=int(h.add_started.gt(0).sum()),add_known_points=float(h.add_known_points.sum())))
    return metrics,common,diags,follow

def baseline_parity(src,rosters,claims,pairs):
    manifest=json.loads((src/"summary.json").read_text());assert manifest["experiment"]=="FI-EDGE-003" and manifest["tests_pass"]
    for n in ("focal_rosters.csv.gz","claims.csv.gz","paired.csv.gz"):
        assert f.sha(src/n)==manifest["file_sha"][n]
    oldr=pd.read_csv(src/"focal_rosters.csv.gz",keep_default_na=False);oldc=pd.read_csv(src/"claims.csv.gz",keep_default_na=False);oldp=pd.read_csv(src/"paired.csv.gz")
    keys=["season","format","seat","week","policy"]
    for old,new,col,k in [(oldr,rosters,["roster","starters","empty"],keys),
                          (oldc,claims,["submitted","add","drop","rank"],keys+["manager"])]:
        a=old[old.policy.isin(ARMS[:2])].sort_values(k).reset_index(drop=True)
        b=new[new.policy.isin(ARMS[:2])].sort_values(k).reset_index(drop=True)
        pd.testing.assert_frame_equal(a[k+col],b[k+col],check_dtype=False)
    k=["season","format","seat","week","tier","arm","reference"]
    a=oldp[oldp.arm.eq("opportunity_value")&oldp.reference.eq("recent_value")].sort_values(k).reset_index(drop=True)
    b=pairs[pairs.arm.eq("opportunity_value")&pairs.reference.eq("recent_value")].sort_values(k).reset_index(drop=True)
    pd.testing.assert_frame_equal(a[k+["delta","changed"]],b[k+["delta","changed"]],check_dtype=False,atol=1e-8)
    return dict(roster_rows=len(oldr[oldr.policy.isin(ARMS[:2])]),claim_rows=len(oldc[oldc.policy.isin(ARMS[:2])]),paired_rows=len(a),exact_decisions=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_drop_retention");arg=ap.parse_args()
    root=Path(arg.source).resolve();out=Path(arg.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(root)
    self_test();scoremap,score_sha=prev.load_scores(root)
    old=Path("fi_draft_research");manifest=json.loads((old/"summary.json").read_text())
    assert f.sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert f.sha(old/"schedule.csv")==manifest["receipts"]["schedule.csv"]["sha256"]
    sched=pd.read_csv(old/"schedule.csv",low_memory=False);z=s.d.verified_inputs()
    raws={y:s.load_weeks(y) for y in YEARS}
    probmap,model_metrics,fits,panel_n,scored_n=fit_panel(z,sched,raws,out)
    pairlog=[];claimlog=[];rosterlog=[];pickups=[];draft_checks=0;skips=[]
    for y in TEST:
        raw=raws[y];game,first=f.v2.kickoff_index(sched,y)
        outpts={(int(r.week),str(r.player_id)):float(r.fantasy_points_ppr) for r in raw.itertuples()}
        rawkey={(int(r.week),str(r.player_id)):(float(r.attempts),float(r.carries),float(r.targets)) for r in raw.itertuples()}
        rawteam={(int(r.week),str(r.player_id)):f.team(r.team) for r in raw.itertuples()}
        rawpos={str(r.player_id):r.position for r in raw.itertuples()}
        assert all(np.isfinite(v).all() and min(v)>=0 for v in rawkey.values())
        def actual(w,p,tier):
            if (w,p) in outpts:return outpts[(w,p)]
            t0=rawteam.get((w-1,p));t1=rawteam.get((w+1,p))
            if tier=="inferred_bye" and t0 and t0==t1 and (w,t0) not in game:return 0.
            return np.nan
        for fmt_name,fmt in s.d.FORMATS.items():
            board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt);keys=[s.key_for(r) for r in rr.itertuples()]
            groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
            prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
            n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS};warm={};states={}
            for seat in range(n):
                rng=np.random.default_rng(np.random.SeedSequence([prev.RULES["seed"],y,n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                draft,_=s.full_draft(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
                room=[[keys[i] for i in team] for team in draft];warm[seat]=prev.init(room);draft_checks+=1
            weekly=s.weekly_records(raw,fmt);history=defaultdict(list);usage=defaultdict(list);teamhist=defaultdict(list)
            by_starter={};opp_starters={};focalmoves=[]
            for w in WEEKS:
                enabled=3<=w<=12;cut=aq.waiver_cutoff(first[w])
                if w>1:
                    last=max(t for (wk,_),t in game.items() if wk==w-1)
                    if last+pd.Timedelta(hours=6)>cut:enabled=False;skips.append((y,fmt_name,w))
                    assert last+pd.Timedelta(hours=6)<=first[w]-l.MARGIN
                base=s.forecasts(prior,groups,history,w);role=aq.acquisition_values(base,groups,usage)
                assert all(not h or h[-1][0]<w for h in history.values())
                team={p:prev.recent_team(teamhist,p,w,game) for p in groups}
                horizon=[{p for p,t in team.items() if t is not None and (j,t) not in game} for j in range(w,min(w+3,15))]
                eligible={p for p,h in history.items() if len(h)>=2 and (h[-1][0]==w-1 or (h[-1][0]==w-2 and team[p] is not None and (w-1,team[p]) not in game))}
                scores=scoremap.get((y,w),{});probs={p:v[0] for p,v in probmap.get((y,w),{}).items()}
                assert all(pd.Timestamp(v[3])==cut for v in scores.values())
                assert all(pd.Timestamp(v[1])==cut for v in probmap.get((y,w),{}).values())
                pen=penalties(groups,prior,base,history,probs)
                if w==5:
                    for seat in range(n):
                        for arm in ARMS:states[(seat,arm)]=copy.deepcopy(warm[seat])
                ctx=ProtectedWeek(groups,base,role,fmt,horizon,eligible,{},w)
                base_ctx=ProtectedWeek(groups,base,base,fmt,horizon,eligible,{},w)
                priority=[(y+w+i)%n for i in range(n)];cache={}
                if w<5:
                    if enabled:
                        for seat in range(n):transact(warm[seat],ctx,base_ctx,scores,"recent_value",seat,priority,True,cache,pen,probs)
                else:
                    for seat in range(n):
                        chosen={}
                        for arm in ARMS:
                            state=states[(seat,arm)];logs=transact(state,ctx,base_ctx,scores,arm,seat,priority,enabled,cache,pen,probs)
                            for lg in logs:
                                x=dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,enabled=enabled,**lg);claimlog.append(x)
                                if lg["focal"] and lg["add"]:focalmoves.append(x)
                            own=state["teams"][seat];line=prev.selected(own,groups,base,fmt,team,w,game)
                            chosen[arm]=line;by_starter[(seat,arm,w)]=set(line)
                            # Same lineup manager for opponent diagnostic; never used in claims.
                            opp_starters[(seat,arm,w)]={p for i,r in enumerate(state["teams"]) if i!=seat for p in prev.selected(r,groups,base,fmt,team,w,game)}
                            rosterlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,roster="|".join(own),starters="|".join(line),empty=len(l.slots(fmt))-len(line)))
                        for tier in ("recorded","inferred_bye"):
                            points={p:v for p in {i for q in chosen.values() for i in q} if np.isfinite(v:=actual(w,p,tier))}
                            for aa,bb in contrasts(fmt):
                                pairlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,tier=tier,arm=aa,reference=bb,
                                    delta=s.paired_delta(chosen[aa],chosen[bb],points),changed=set(chosen[aa])!=set(chosen[bb])))
                for p,(pos,score) in weekly.get(w,{}).items():
                    if p not in groups:groups[p]=pos
                    if groups[p]==pos:
                        history[p].append((w,score));usage[p].append((w,*rawkey[(w,p)]));t=rawteam.get((w,p))
                        if t:teamhist[p].append((w,t))
            for m in focalmoves:
                p=m["add"];d=m["drop"];w=m["week"];seat=m["seat"]-1;arm=m["policy"]
                vals=[outpts.get((j,p),np.nan) for j in range(w,w+3)];drops=[outpts.get((j,d),np.nan) for j in range(w,w+3)]
                def label(pid,v):
                    if rawpos.get(pid) not in START:return False,True
                    hits=sum(np.isfinite(x) and x>=START[rawpos[pid]] for x in v);miss=sum(not np.isfinite(x) for x in v)
                    return hits>=2,hits<2 and hits+miss>=2
                ah,au=label(p,vals);dh,du=label(d,drops)
                start=[p in by_starter.get((seat,arm,j),set()) for j in range(w,w+3)]
                rival=[d in opp_starters.get((seat,arm,j),set()) for j in range(w,w+3)]
                pickups.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,add=p,drop=d,penalty=m["penalty"],
                   drop_probability=m["drop_probability"],add_documented=ah,add_unresolved=au,drop_documented=dh,drop_unresolved=du,
                   add_started=sum(start),add_known_points=sum(v for v,i in zip(vals,start) if i and np.isfinite(v)),
                   opponent_started_drop=sum(rival),opponent_drop_known_points=sum(v for v,i in zip(drops,rival) if i and np.isfinite(v)),
                   add0=vals[0],add1=vals[1],add2=vals[2],drop0=drops[0],drop1=drops[1],drop2=drops[2]))
            print("FORMAT_COMPLETE",y,fmt_name,len(focalmoves),flush=True)
    pairs=pd.DataFrame(pairlog);claims=pd.DataFrame(claimlog);rosters=pd.DataFrame(rosterlog);picks=pd.DataFrame(pickups)
    assert draft_checks==100 and len(rosters)==5000 and len(pairs)==12000
    parity=baseline_parity(root/"fi_waiver_edge_replay",rosters,claims,pairs)
    metrics,common,diagnostics,follow=summarize(pairs,claims,picks)
    for q,n in [(pairs,"paired"),(claims,"claims"),(rosters,"focal_rosters"),(picks,"pickup_followups")]:
        q.to_csv(out/f"{n}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    j=f.cleanjson(dict(experiment="FI-EDGE-004",status="EXPLORATORY_COMPETITIVE_SYNTHETIC",source_score_sha=score_sha,rules=RULES,
       feature_names=FEATURES,panel_rows=panel_n,scored_rows=scored_n,training_fits=fits,model_metrics=model_metrics,
       draft_scenarios=draft_checks,roster_weeks=len(rosters),paired_rows=len(pairs),claims_rows=len(claims),pickup_rows=len(picks),
       parity=parity,skips=skips,metrics=metrics,common=common,claims=diagnostics,pickups=follow,tests_pass=True,mutation_pass=True,
       file_sha={p.name:f.sha(p) for p in out.glob("*.csv.gz")},
       limitations=["Reused historical seasons and synthetic ownership, no injury/current roster reports or live predictions. 2025 not untouched holdout.",
        "Format-specific reference chosen after FI-EDGE-003; same old draft/waiver/lineup settings, two bench slots, 1QB, no trades/FAAB, competitors use recent utility.",
        "Flat penalty .75; earlier anchor recovery component excludes already-counted churn; learned penalty 2*probability of two documented starter-level games over current+next2, .75 unknown. Not a dollar or true point forecast. No hard veto; operator-defined.",
        "Unknown outcomes remain unresolved; pair differences cancel shared starters; no sum extrapolation to full leagues. Opponent-started dropped-player diagnostic not causal because ownership diverges; scenarios share NFL outcomes."]))
    (out/"summary.json").write_text(json.dumps(j,indent=2,allow_nan=False)+"\n")
    for q in common:
        if q["tier"]=="recorded" and q["scope"]!="all":print("COMMON",q,flush=True)
    print("DONE",len(rosters),len(pairs),len(claims),len(picks),parity,flush=True)
if __name__=="__main__":main()
