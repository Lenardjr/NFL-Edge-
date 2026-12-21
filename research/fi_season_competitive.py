"""FI-SEASON-008: competitive persistent waivers, fixed research policies.
No actual ownership, FAAB, new independent seasons or production decisions.
"""
from collections import Counter,defaultdict
import hashlib,json,copy
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_replay as s
import fi_season_availability as a
import fi_season_continuity as c
import fi_season_lineup_timing as l
import fi_season_acquisition as aq
from fi_draft_baseline import clean

OUT=Path("fi_season_competitive")
FRONT=Path("fi_season_early_frontier")
FRONT_MANIFEST=Path("data/fi_draft_research/season-early-frontier-run-50426271973-1.json")
SCORE_SHA="3abe4148e635196200d78930a4aa8e6b5600f4394addb9898ace65d3b54ee664"
ARMS=("baseline","opportunity","cost_watch_only","watch_now","watch_delayed")
COMPS=(("opportunity","baseline"),("cost_watch_only","opportunity"),("watch_now","cost_watch_only"),("watch_delayed","cost_watch_only"),("watch_now","baseline"),("watch_delayed","baseline"))
TIERS=("recorded","continuity_bye","extended_sensitivity")
YEARS=range(2021,2025); EVAL=range(5,15)
MIN_GAIN=1.;DROP_COST=.5;REVERSAL_COST=.75;WATCH_BONUS=.75
NOW_GATE=.30;DELAY_GATE=.10;MAX_CLAIMS=3;SHORT=3;COOLDOWN=3
START={"RB":12.,"WR":12.,"TE":10.}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Week:
    def __init__(self,groups,base,role,fmt,horizon,eligible,scores,w):
        self.ids=sorted(groups);self.idx={p:i for i,p in enumerate(self.ids)}
        self.positions=list(fmt["required"]);self.req=np.array([fmt["required"][p] for p in self.positions])
        self.group=np.array([self.positions.index(groups[p]) for p in self.ids]);self.qb=self.positions.index("QB")
        self.values={"base":np.array([base[p] for p in self.ids]),"role":np.array([role[p] for p in self.ids])}
        self.block=np.array([[p in h for p in self.ids] for h in horizon],dtype=bool)
        self.eligible=set(eligible);self.scores=scores;self.w=w;self.flex=fmt["flex"];self.fmt=fmt
        # Pre-sort; actual free status differs by room and policy, never use future ownership.
        self.order={}
        for source,v in [("base",base),("role",role)]:
            self.order[source]={g:sorted((p for p in eligible if groups[p]==g),key=lambda p:(-v[p],p)) for g in self.positions}

    def utilities(self,mat,which):
        # Every row is a roster; required starters then FLEX then 20% bench credit.
        # -inf masks unavailable players; missing slots contribute zero explicitly.
        gr=self.group[mat];vv=self.values[which][mat];total=np.zeros(len(mat))
        for unavailable in self.block:
            val=np.where(unavailable[mat],-np.inf,vv)
            points=np.zeros(len(mat));flex=[]
            for j,n in enumerate(self.req):
                q=np.sort(np.where(gr==j,val,-np.inf),axis=1)[:,::-1]
                points+=np.where(np.isfinite(q[:,:n]),q[:,:n],0.).sum(axis=1)
                extras=q[:,n:]
                if j==self.qb:points+=aq.BENCH_WEIGHT*np.where(np.isfinite(extras),extras,0.).sum(axis=1)
                else:flex.append(extras)
            extra=np.sort(np.concatenate(flex,axis=1),axis=1)[:,::-1]
            points+=np.where(np.isfinite(extra[:,:self.flex]),extra[:,:self.flex],0.).sum(axis=1)
            points+=aq.BENCH_WEIGHT*np.where(np.isfinite(extra[:,self.flex:]),extra[:,self.flex:],0.).sum(axis=1)
            total+=points
        return total/len(self.block)

    def shortlist(self,free,extra):
        ids=set(extra)&free
        for ordered in self.order.values():
            for order in ordered.values():
                n=0
                for p in order:
                    if p in free:
                        ids.add(p);n+=1
                        if n==SHORT:break
        return sorted(ids)

    def watches(self,free,last):
        # Candidate archive restricts scope to mostly-free historical synthetic pool;
        # actual simulated room free status is an additional condition.
        current=set()
        for pos in ("RB","WR","TE"):
            q=[p for p in free if p in self.scores and self.scores[p][0]==pos and self.w-last.get(p,-100)>=COOLDOWN]
            if q:current.add(min(q,key=lambda p:(-self.scores[p][1],p)))
        previous={p for p,t in last.items() if t==self.w-1 and p in free and p in self.scores}
        now={p for p in current if self.scores[p][2]>=NOW_GATE}
        delayed={p for p in previous if self.scores[p][3]>=DELAY_GATE}
        return current,previous,now,delayed

    def claims(self,roster,short,arm,added,signals):
        if not short:return []
        which="base" if arm=="baseline" else "role"
        cost=arm in ("cost_watch_only","watch_now","watch_delayed")
        orig=np.array([self.idx[p] for p in roster]);r=len(orig)
        cand=np.array([self.idx[p] for p in short])
        # Enumerate legal replacements, vectorized for every possible drop.
        rep=np.repeat(cand,r);drops=np.tile(np.arange(r),len(cand))
        mat=np.tile(orig,(len(rep),1));mat[np.arange(len(rep)),drops]=rep
        gr=self.group[mat]
        counts=np.stack([(gr==j).sum(1) for j in range(len(self.req))],axis=1)
        legal=(counts>=self.req).all(1)&(counts[:,self.qb]<=2)&((counts-self.req).sum(1)-(counts[:,self.qb]-self.req[self.qb])>=self.flex)
        mat,rep,drops=mat[legal],rep[legal],drops[legal]
        if len(mat)==0:return []
        raw=self.utilities(mat,which)-self.utilities(orig[None,:],which)[0]
        fees=np.array([(DROP_COST+(REVERSAL_COST if self.w-added.get(roster[d],-100)<=1 else 0.)) if cost else 0. for d in drops])
        gain=raw-fees
        bonus=np.array([WATCH_BONUS if self.ids[p] in signals else 0. for p in rep])
        # Signal affects priority only, never makes a sub-hurdle move eligible.
        ix=np.flatnonzero(gain>MIN_GAIN+1e-8)
        rank=sorted(ix,key=lambda i:(-round(float(gain[i]+bonus[i]),10),self.ids[rep[i]],roster[drops[i]]))
        found=[];seen=set()
        for i in rank:
            p=self.ids[rep[i]]
            if p in seen:continue
            found.append(dict(add=p,drop=roster[drops[i]],raw=float(raw[i]),cost=float(fees[i]),gain=float(gain[i]),bonus=float(bonus[i])))
            seen.add(p)
            if len(found)==MAX_CLAIMS:break
        return found

def initialize(room):
    return dict(teams=[list(r) for r in room],added=[{} for r in room],watches={})

def settle(teams,claims,order,open_pool):
    # All submissions freeze before priority order. No same-round newly dropped player.
    result=[list(r) for r in teams];won={};taken=set()
    for seat in order:
        for rank,m in enumerate(claims[seat],1):
            p=m["add"];d=m["drop"]
            assert p in open_pool and d in teams[seat]
            if p in taken:continue
            assert d in result[seat]
            result[seat]=[x for x in result[seat] if x!=d]+[p]
            taken.add(p);won[seat]={**m,"rank":rank};break
    assert len({p for r in result for p in r})==sum(map(len,result))
    return result,won

def transaction(state,ctx,focal,arm,priority,enabled):
    room=state["teams"];owned={p for r in room for p in r};free=ctx.eligible-owned
    current,previous,now,delayed=ctx.watches(free,state["watches"]) if enabled else (set(),set(),set(),set())
    short=ctx.shortlist(free,current|previous) if enabled else []
    signals=now if arm=="watch_now" else delayed if arm=="watch_delayed" else set()
    claims=[ctx.claims(r,short,arm if i==focal else "baseline",state["added"][i],signals if i==focal else set()) for i,r in enumerate(room)] if enabled else [[] for r in room]
    top=Counter(q[0]["add"] for q in claims if q)
    result,won=settle(room,claims,priority,free)
    for i,r in enumerate(result):
        assert len(r)==len(room[i])
        assert s.signature(r,{p:ctx.positions[ctx.group[ctx.idx[p]]] for p in r},ctx.fmt)
        if i in won:state["added"][i][won[i]["add"]]=ctx.w
    state["teams"]=result
    for p in current:state["watches"][p]=ctx.w
    logs=[]
    for i,q in enumerate(claims):
        m=won.get(i,{})
        logs.append(dict(manager=i+1,focal=i==focal,priority=priority.index(i)+1,claims=len(q),first_claim=q[0]["add"] if q else "",
            submitted="|".join(x["add"]+":"+x["drop"] for x in q),top_contested=bool(q and top[q[0]["add"]]>1),
            first_lost=bool(q and (not m or m["rank"]>1)),moved=bool(m),add=m.get("add",""),drop=m.get("drop",""),rank=m.get("rank",0),
            raw=m.get("raw",0.),cost=m.get("cost",0.),gain=m.get("gain",0.),bonus=m.get("bonus",0.),now_qualified=bool(m and m["add"] in now),
            delayed_qualified=bool(m and m["add"] in delayed),watch="|".join(sorted(current)) if i==focal else "",
            previous_watch="|".join(sorted(previous)) if i==focal else "",now_candidates=len(now) if i==focal else 0,
            delayed_candidates=len(delayed) if i==focal else 0,free=len(free) if i==focal else 0,scored_free=sum(p in ctx.scores for p in free) if i==focal else 0))
    return logs

def self_test():
    fmt={"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","z":"REC","x":"RB","q2":"QB"}
    base={"q":12.,"r":10.,"a":8.,"b":5.,"z":14.,"x":15.,"q2":4.}
    horizon=[set(),{"r"},{"a","z"}]
    ctx=Week(g,base,base,fmt,horizon,{"z","x","q2"},{"z":("WR",10,.4,.2)},5)
    r=["q","r","a","b"]
    mat=np.array([[ctx.idx[p] for p in r],[ctx.idx[p] for p in ["q","r","a","z"]]])
    assert np.allclose(ctx.utilities(mat,"base"),[aq.depth_utility(r,g,base,horizon,fmt),aq.depth_utility(["q","r","a","z"],g,base,horizon,fmt)])
    q=ctx.claims(r,["z","x","q2"],"watch_now",{},{"z"})
    assert q and all(x["gain"]>MIN_GAIN and x["raw"]>x["cost"] for x in q)
    assert not ctx.claims(r,["q2"],"watch_now",{},{"q2"})
    teams=[["a"],["b"],["c"]];cs=[[dict(add="z",drop="a")],[dict(add="z",drop="b"),dict(add="x",drop="b")],[]]
    after,win=settle(teams,cs,[0,1,2],{"z","x"})
    assert after==[["z"],["x"],["c"]] and win[1]["rank"]==2
    after,win=settle(teams,cs,[1,0,2],{"z","x"})
    assert after==[["a"],["z"],["c"]] and 0 not in win
    print("UTILITY_COMPETITION_ABSTENTION_TESTS_PASS",flush=True)

def summarize(f):
    comp=[];common=[]
    for (tier,fmt,arm,ref),g in f.groupby(["tier","format","arm","reference"]):
        for scope,h in [("all",g),("transactions",g[g.week.le(12)]),("followthrough",g[g.week.gt(12)])]:
            q=h[h.delta.notna()];annual=q.groupby("season").delta.mean()
            full=q.groupby(["season","seat"]).delta.agg(["size","sum"]);full=full[full["size"].eq(h.week.nunique())]
            comp.append(dict(tier=tier,format=fmt,arm=arm,reference=ref,scope=scope,attempts=len(h),resolved=len(q),
               mean=float(q.delta.mean()),changed=int(q.changed.sum()),positive_years=int(annual.gt(1e-8).sum()),by_year=annual.to_dict(),
               higher=int(q.delta.gt(1e-8).sum()),lower=int(q.delta.lt(-1e-8).sum()),complete_rooms=len(full),complete_mean_sum=float(full["sum"].mean())))
    for (tier,fmt),g in f.groupby(["tier","format"]):
        for scope,h in [("all",g),("transactions",g[g.week.le(12)]),("followthrough",g[g.week.gt(12)])]:
            q=h.pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta").dropna()
            common.append(dict(tier=tier,format=fmt,scope=scope,n=len(q),attempts=h[["season","seat","week"]].drop_duplicates().shape[0],
                 means=[dict(arm=x,reference=y,mean=float(q[(x,y)].mean()),by_year=q[(x,y)].groupby("season").mean().to_dict()) for x,y in COMPS]))
    return comp,common

def main():
    self_test();OUT.mkdir(exist_ok=True);l.OUT=OUT
    front=json.loads(FRONT_MANIFEST.read_text());assert front==json.loads((FRONT/"summary.json").read_text())
    sp=FRONT/"retrospective_scores.csv";assert sha(sp)==SCORE_SHA
    scores=pd.read_csv(sp,dtype={"pid":str});assert len(scores)==11912 and not scores.duplicated(["format","season","week","pid"]).any()
    assert np.isfinite(scores[["opportunity","role_model","immediate_role"]].to_numpy()).all()
    scoremap={(fmt,int(y),int(w)):{r.pid:(r.position,float(r.opportunity),float(r.role_model),float(r.immediate_role)) for r in g.itertuples()} for (fmt,y,w),g in scores.groupby(["format","season","week"])}
    cont=json.loads(l.MANIFEST.read_text());assert cont==json.loads((l.CONT/"summary.json").read_text())
    prev=json.loads(c.PREV_MANIFEST.read_text());assert prev==json.loads((c.PREV/"summary.json").read_text())
    old=json.loads(a.ORIGINAL.read_text());assert old==json.loads((a.FROZEN/"summary.json").read_text())
    ini=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False);ini=ini[ini.week.eq(1)&ini.arm.eq("adaptive_waiver")]
    om=json.loads((s.d.OLD/"summary.json").read_text());sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv";a.verify_file(sp,om);a.verify_file(mp,om)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    rolemanifest=json.loads(c.ROLE_MANIFEST.read_text());assert rolemanifest==json.loads((c.ROLE/"summary.json").read_text())
    assert sha(c.ROLE/"trades.csv")==rolemanifest["receipts"]["trades.csv"]["sha256"]
    events,cross,_=c.trades(pd.read_csv(c.ROLE/"trades.csv",low_memory=False),master)
    z=s.d.verified_inputs()
    claimslog=[];rosterlog=[];pairlog=[];follow=[];skips=[];draft_checks=0;evidence_count=0
    for y in YEARS:
        raw=s.load_weeks(y).sort_values(["week","player_id"])
        rawkey={(int(r.week),str(r.player_id)):(float(r.attempts),float(r.carries),float(r.targets)) for r in raw.itertuples()}
        assert all(np.isfinite(v).all() and min(v)>=0 for v in rawkey.values())
        universe=set(raw.player_id.astype(str))|{s.key_for(r) for r in z[z.season.eq(y)].itertuples()}
        roster,clubs,snaps,inj,game,sched,dates,report=l.audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross)
        tstat=l.stat_team(raw);out=l.recorded_outcomes(raw);cache={}
        def actual(w,p,tier):
            if (w,p) in out:return out[(w,p)]
            k=(w,p)
            if k not in cache:
                ev=a.evidence(w,p,roster,snaps,cross,sched,True)
                co,_=c.continuity(w,p,ev,roster,clubs,dates,cross,events)
                il=c.out_label(w,p,ev,roster,inj,dates,cross)
                cache[k]=(ev,co,il)
            return 0. if c.accept(tier,*cache[k]) else np.nan
        for fmt_name,fmt in s.d.FORMATS.items():
            board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt)
            keys=[s.key_for(r) for r in rr.itertuples()]
            groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
            prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
            n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS}
            rooms={};warm={};states={}
            for seat in range(n):
                rng=np.random.default_rng(np.random.SeedSequence([20261218,y,n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                draft,_=s.full_draft(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
                room=[[keys[i] for i in team] for team in draft]
                expected=ini[ini.season.eq(y)&ini.format.eq(fmt_name)&ini.seat.eq(seat+1)].iloc[0].roster.split("|")
                assert room[seat]==expected
                warm[seat]=initialize(room);draft_checks+=1
            weekly=s.weekly_records(raw,fmt);history=defaultdict(list);usage=defaultdict(list)
            for w in range(1,15):
                base=s.forecasts(prior,groups,history,w);role=aq.acquisition_values(base,groups,usage)
                first=min(t for (wk,_),t in game.items() if wk==w);cut=aq.waiver_cutoff(first)
                enabled=3<=w<=12
                if w>1:
                    last=max(t for (wk,_),t in game.items() if wk==w-1)
                    if last+pd.Timedelta(hours=6)>cut:
                        if enabled:skips.append((y,fmt_name,w));enabled=False
                    assert last+pd.Timedelta(hours=6)<=first-l.MARGIN
                pr={k:v for k,v in roster.items() if k[0]<w};pt={k:v for k,v in tstat.items() if k[0]<w}
                reps={p:r for (wk,p),r in report.items() if wk==w}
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
                        for arm in ARMS:states[(seat,arm)]=copy.deepcopy(warm[seat])
                ctx=Week(groups,base,role,fmt,horizon,eligible,scoremap.get((fmt_name,y,w),{}),w)
                # Predetermined rotating priority, no results or forecast in ordering.
                priority=[(y+w+i)%n for i in range(n)]
                if w<5:
                    if enabled:
                        for seat in range(n):transaction(warm[seat],ctx,seat,"baseline",priority,True)
                else:
                    for seat in range(n):
                        chosen={};conflict=False
                        for arm in ARMS:
                            state=states[(seat,arm)]
                            logs=transaction(state,ctx,seat,arm,priority,enabled)
                            for log in logs:claimslog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,enabled=enabled,**log))
                            own=state["teams"][seat];tm={p:tl[p] for p in own}
                            plan=l.plan(own,groups,base,fmt,tm,game,w,reps,True);chosen[arm]=plan["starters"]
                            for p,t in tm.items():
                                if t is None:continue
                                ot=tstat.get((w,p));rt,rs=roster.get((w,p),(None,None))
                                if (ot and ot!=t) or (rt and rs in c.CONTRACTED and rt!=t):conflict=True
                            rosterlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,roster="|".join(own),starters="|".join(plan["starters"]),empty=len(l.slots(fmt))-len(plan["starters"])))
                        for tier in TIERS:
                            points={p:v for p in {i for q in chosen.values() for i in q} if np.isfinite(v:=actual(w,p,tier))}
                            for aa,bb in COMPS:
                                delta=s.paired_delta(chosen[aa],chosen[bb],points) if not conflict else np.nan
                                pairlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,tier=tier,arm=aa,reference=bb,delta=delta,
                                    changed=set(chosen[aa])!=set(chosen[bb]),team_conflict=conflict))
                # All current statistics become available only following decisions.
                for p,(pos,score) in weekly.get(w,{}).items():
                    if p not in groups:groups[p]=pos
                    if groups[p]==pos:
                        history[p].append((w,score));usage[p].append((w,*rawkey[(w,p)]))
            # Outcomes of pickups, after all decisions. Strict recorded quarter.
            rawpos={str(r.player_id):r.position for r in raw.itertuples()}
            for m in [q for q in claimslog if q["season"]==y and q["format"]==fmt_name and q["focal"] and q["moved"]]:
                p=m["add"];w=m["week"];pos=rawpos.get(p)
                if pos not in START:continue
                v=[out.get((j,p),np.nan) for j in range(w,w+3)]
                hits=[np.isfinite(x) and x>=START[pos] for x in v];miss=sum(not np.isfinite(x) for x in v)
                follow.append(dict(season=y,format=fmt_name,seat=m["seat"],week=w,policy=m["policy"],add=p,drop=m["drop"],bonus=m["bonus"],
                  documented=sum(hits)>=2,confirmed_early=bool(np.isfinite(v[0]) and not hits[0] and hits[1] and hits[2]),unresolved=bool(sum(hits)<2 and sum(hits)+miss>=2),
                  outcome0=v[0],outcome1=v[1],outcome2=v[2]))
            print("COMPETITIVE_FORMAT_COMPLETE",y,fmt_name,flush=True)
        evidence_count+=len(cache)
    assert draft_checks==80
    f=pd.DataFrame(pairlog);cl=pd.DataFrame(claimslog);r=pd.DataFrame(rosterlog);fo=pd.DataFrame(follow)
    assert len(r)==4000 and len(f)==14400
    comp,common=summarize(f)
    diag=[]
    for (fmt,arm,focal),g in cl[cl.enabled].groupby(["format","policy","focal"]):
        diag.append(dict(format=fmt,policy=arm,focal=bool(focal),manager_weeks=len(g),submitting=int(g.claims.gt(0).sum()),moves=int(g.moved.sum()),
            contested=int(g.top_contested.sum()),first_lost=int(g.first_lost.sum()),fallback_wins=int(g["rank"].gt(1).sum()),
            no_claim=int(g.claims.eq(0).sum()),claimed_but_no_move=int((g.claims.gt(0)&~g.moved).sum()),bonus_moves=int(g.bonus.gt(0).sum()),
            now_qualified_moves=int(g.now_qualified.sum()),delayed_qualified_moves=int(g.delayed_qualified.sum()),now_candidate_weeks=int(g.now_candidates.gt(0).sum()),
            delayed_candidate_weeks=int(g.delayed_candidates.gt(0).sum()),mean_free=float(g.free.mean()),mean_scored_free=float(g.scored_free.mean())))
    followdiag=[]
    for (fmt,arm),g in fo.groupby(["format","policy"]):
        for scope,h in [("all",g),("bonus",g[g.bonus.gt(0)])]:
            followdiag.append(dict(format=fmt,policy=arm,scope=scope,n=len(h),documented=int(h.documented.sum()),early=int(h.confirmed_early.sum()),unresolved=int(h.unresolved.sum())))
    f.to_csv(OUT/"paired.csv",index=False);cl.to_csv(OUT/"claims.csv",index=False);r.to_csv(OUT/"focal_rosters.csv",index=False);fo.to_csv(OUT/"pickup_followups.csv",index=False)
    report=clean(dict(experiment="FI-SEASON-008",status="EXPLORATORY_COMPETITIVE_WAIVER",source_frontier_run=50426271973,score_sha=SCORE_SHA,
       tests_passed=True,draft_checks=draft_checks,roster_weeks=len(r),paired_contrasts=len(f),claim_rows=len(cl),new_outcome_evidence=evidence_count,skipped_cutoffs=skips,
       comparisons=comp,common=common,claims=diag,pickup_followups=followdiag,
       limits=["80 synthetic draft scenarios, 2021-24 reused seasons. Identical competitive baseline warmup W3-4 and fork W5; waiver W5-12, no acquisitions W13-14, score W5-14. All managers persistent rosters, one move/week maximum. Static rotating priority, up to 3 distinct precomputed claims, no same-round dropped player; no actual FAAB or ownership.",
       "Week cutoff and audited prior history/schedule, same kickoff-aware base lineup for every arm. Shared sorted top 3 per group from base/role plus current and prior watch shortlist; known team bye/report OUT only. Three-calendar-week projected starter utility plus 20% bench credit, required positions, gain >1. Opportunity forecast same 005 blend. Cost .5 per transaction plus .75 if drop acquired within one week; watch bonus .75 priority only after gain clears hurdle.",
       "Watch top 1 each RB/WR/TE per room among actual free eligible archived candidates, 3-week cooldown; 30% archived any-breakout threshold current watch, 10% next-cutoff immediate probability for previous watch. Archived synthetic majority-free pool limits coverage; scores not calibrated future value. Cost_watch_only records same watch but does not prioritize.",
       "Outcomes paired by identical room/week, shared players cancel, unresolved differing players excluded; team contradictions exclude scenario-week. Inferred-bye and extended sensitivity separate. No outcome use in claims; repeated rooms/seasons not independent, no championship, ESPN or real acquisition superiority. Pickup diagnostic selection differs across policies, missing outcomes retained."]
    ))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("COMPETITIVE_COMPLETE",len(r),len(f),len(cl),flush=True)
    print("COMMON",json.dumps([v for v in report["common"] if v["tier"]=="continuity_bye" and v["scope"]=="all"]),flush=True)
if __name__=="__main__":main()
