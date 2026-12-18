"""FI-SEASON-005: persistent acquisition-factor experiment, same lineup manager.
Historical dates and roster observations are retrospective; development only.
"""
import json
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_replay as s
import fi_season_availability as a
import fi_season_continuity as c
import fi_season_continuity_v2 as v2
import fi_season_lineup_timing as l
from fi_draft_baseline import clean

OUT=Path("fi_season_acquisition")
POLICIES=("active_baseline","opportunity","retention","opportunity_retention")
COMPS=(("opportunity","active_baseline"),("retention","active_baseline"),("opportunity_retention","active_baseline"),("opportunity_retention","opportunity"))
TIERS=l.TIERS
MIN_GAIN=1.0 # projected PPR utility per planned week, fixed before rerun
BENCH_WEIGHT=.20
OPP_WEIGHT=.25

def waiver_cutoff(first):
    # Wednesday noon ET preceding first game. If a rare game begins earlier,
    # don't pretend a later transaction happened before kickoff.
    loc=first.tz_convert("America/New_York")
    day=loc.date()-pd.Timedelta(days=(loc.weekday()-2)%7)
    t=pd.Timestamp(str(day)).tz_localize("America/New_York")+pd.Timedelta(hours=12)
    return t.tz_convert("UTC") if t.tz_convert("UTC")<first-l.MARGIN else first-l.MARGIN

def projected_opportunity(h,pos):
    recent=h[-2:]
    if len(recent)<2:return None
    # Frozen opportunity weights from earlier acquisition work; QB extension
    # uses attempts/rushes. Penalize single-game spikes with a two-game floor.
    v=[.42*q[1]+.65*q[2] if pos=="QB" else .65*q[2]+1.5*q[3] for q in recent]
    return .65*float(np.mean(v))+.35*float(min(v))

def acquisition_values(base,groups,usage):
    result=dict(base)
    for p in groups:
        v=projected_opportunity(usage.get(p,[]),groups[p])
        if v is not None:result[p]=(1-OPP_WEIGHT)*base[p]+OPP_WEIGHT*v
    return result

def depth_utility(roster,groups,value,unavailable,fmt):
    """Average planned lineup + reserve credit over nonempty horizon.
    Position requirements (QB is not FLEX) and byes apply to each week."""
    total=0.
    req=fmt["required"]
    for blocked in unavailable:
        pool=[p for p in roster if p not in blocked]
        remaining=[]
        points=0.
        for g,n in req.items():
            q=sorted((value[p] for p in pool if groups[p]==g),reverse=True)
            points+=sum(q[:n])
            if g!="QB":remaining.extend(q[n:])
            else:points+=BENCH_WEIGHT*sum(q[n:])
        remaining.sort(reverse=True)
        points+=sum(remaining[:fmt["flex"]])+BENCH_WEIGHT*sum(remaining[fmt["flex"]:])
        total+=points
    return total/len(unavailable)

def retain_penalty(p,base,prior,history,added,w):
    # Protect depressed preseason expectations while evidence is limited,
    # not a hard veto. One-week cooldown cost for recently acquired players.
    n=len(history.get(p,[]))
    recovery=.5*max(0.,prior.get(p,0.)-base[p])*3/(3+n)
    churn=.75 if p in added and w-added[p]<=1 else 0.
    return recovery+churn

def shortlist(free,groups,base,role):
    pool=set()
    for pos in set(groups[p] for p in free):
        ids=[p for p in free if groups[p]==pos]
        for value in (base,role):
            pool.update(sorted(ids,key=lambda p:(-value[p],p))[:4])
    return sorted(pool)

def choose(roster,opponents,groups,base,role,history,usage,prior,added,w,fmt,unavailable,teammap,schedule,policy,enabled):
    roster=list(roster);owned=set(roster)|opponents
    if not enabled or w<3:return roster,None
    # Only earlier recorded participants, including a prior-week bye exception.
    free=[]
    for p in groups:
        h=history.get(p,[])
        if p in owned or len(h)<2:continue
        last=h[-1][0]
        if last==w-1 or (last==w-2 and teammap[p] is not None and (w-1,teammap[p]) not in schedule):
            free.append(p)
    short=shortlist(free,groups,base,role)
    value=role if policy in ("opportunity","opportunity_retention") else base
    use_retention=policy in ("retention","opportunity_retention")
    initial=depth_utility(roster,groups,value,unavailable,fmt)
    best=MIN_GAIN;move=None;result=roster
    for p in short:
        for drop in roster:
            nxt=[i for i in roster if i!=drop]+[p]
            if not s.signature(nxt,groups,fmt):continue
            raw=depth_utility(nxt,groups,value,unavailable,fmt)-initial
            penalty=retain_penalty(drop,base,prior,history,added,w) if use_retention else 0.
            net=raw-penalty
            if net>best+1e-8:
                best=net;result=nxt;move=(p,drop,raw,penalty,net)
    if move:
        assert move[0] not in owned and move[1] in roster and set(result)==(set(roster)-{move[1]})|{move[0]}
    return result,move

def self_test():
    fmt={"required":{"QB":1,"RB":1,"REC":1},"flex":1}
    g={"q":"QB","r":"RB","a":"REC","b":"REC","c":"REC","new":"REC","owned":"REC"}
    own=["q","r","a","b","c"]
    base={"q":12,"r":11,"a":10,"b":8,"c":3,"new":14,"owned":50}
    history={p:[(1,3.),(2,3.)] for p in g}
    usage={p:[(1,0.,3.,10.),(2,0.,3.,10.)] for p in g}
    role=acquisition_values(base,g,usage)
    t={p:"T" for p in g}
    prior=dict(base);prior["c"]=30
    r,m=choose(own,{"owned"},g,base,role,history,usage,prior,{},3,fmt,[set()],t,{(2,"T"):"game"},"active_baseline",True)
    assert m and m[0]=="new" and "owned" not in r and "c" not in r
    assert retain_penalty("c",base,prior,history,{},3)>0
    assert retain_penalty("c",base,prior,history,{"c":2},3)>retain_penalty("c",base,prior,history,{},3)
    assert choose(own,{"owned"},g,base,role,history,usage,prior,{},3,fmt,[set()],t,{},"active_baseline",False)[1] is None
    assert projected_opportunity([(1,0.,4.,1.),(2,0.,4.,12.)],"REC")<(.65*4+1.5*6.5)
    print("ACQUISITION_RETENTION_TESTS_PASS",flush=True)

def summarize(frame):
    r=[];common=[]
    for (tier,fmt,arm,ref),g in frame.groupby(["tier","format","arm","reference"]):
        q=g[g.delta.notna()];changed=q[q.changed]
        annual=q.groupby("season").delta.mean()
        full=g.groupby(["season","seat"]).delta.agg(["count","sum"])
        full=full[full["count"].eq(s.WEEKS)]
        r.append(dict(tier=tier,format=fmt,arm=arm,reference=ref,attempts=len(g),resolved=len(q),mean_delta=float(q.delta.mean()),
          changed_resolved=len(changed),changed_mean=float(changed.delta.mean()),higher=int(q.delta.gt(1e-8).sum()),
          lower=int(q.delta.lt(-1e-8).sum()),positive_years=int(annual.gt(0).sum()),years=len(annual),by_year=annual.to_dict(),
          complete_scenarios=len(full),complete_mean_delta=float(full["sum"].mean())))
    for (tier,fmt),g in frame.groupby(["tier","format"]):
        p=g.pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta").dropna()
        common.append(dict(tier=tier,format=fmt,n=len(p),means=[dict(arm=x,reference=y,mean=float(p[(x,y)].mean())) for x,y in COMPS]))
    return r,common

def main():
    self_test();OUT.mkdir(exist_ok=True);l.OUT=OUT
    cont=json.loads(l.MANIFEST.read_text())
    if cont!=json.loads((l.CONT/"summary.json").read_text()):raise ValueError("Continuity manifest")
    prev=json.loads(c.PREV_MANIFEST.read_text())
    if prev!=json.loads((c.PREV/"summary.json").read_text()):raise ValueError("Availability manifest")
    old=json.loads(a.ORIGINAL.read_text())
    if old!=json.loads((a.FROZEN/"summary.json").read_text()):raise ValueError("Frozen replay manifest")
    frozen=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False)
    initial=frozen[frozen.season.lt(2025)&frozen.week.eq(1)&frozen.arm.eq("adaptive_waiver")]
    assert len(initial)==140
    oldmanifest=json.loads((s.d.OLD/"summary.json").read_text())
    sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv"
    a.verify_file(sp,oldmanifest);a.verify_file(mp,oldmanifest)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    roles=json.loads(c.ROLE_MANIFEST.read_text())
    if roles!=json.loads((c.ROLE/"summary.json").read_text()) or c.digest(c.ROLE/"trades.csv")!=roles["receipts"]["trades.csv"]["sha256"]:raise ValueError("Trade receipt")
    events,cross,_=c.trades(pd.read_csv(c.ROLE/"trades.csv",low_memory=False),master)
    z=s.d.verified_inputs()
    evidence=pd.read_csv(l.CONT/"continuity_evidence.csv",dtype={"pid":str})
    oldev={(int(r.season),int(r.week),r.pid):(bool(r.observed),r.previous_evidence,r.continuity,r.injury) for r in evidence.itertuples()}
    pairs=[];ledgers=[];moves=[];move_followups=[];evlog=[];checks=0;conflicts=0;skipped=[];replayed_ev=0
    for y in range(2018,2025):
        raw=s.load_weeks(y).sort_values(["week","player_id"])
        for f in ("attempts","carries","targets"):
            raw[f]=pd.to_numeric(raw[f],errors="raise")
            if not np.isfinite(raw[f]).all() or (raw[f]<0).any():raise ValueError("Bad opportunity counts")
        rawkey={(int(r.week),str(r.player_id)):(float(r.attempts),float(r.carries),float(r.targets)) for r in raw.itertuples()}
        universe=set(raw.player_id.astype(str))|{s.key_for(r) for r in z[z.season.eq(y)].itertuples()}
        roster,clubs,snaps,inj,game,sched,dates,report=l.audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross)
        prior_team=l.stat_team(raw);out=l.recorded_outcomes(raw);outcache={}
        for fmt_name,fmt in s.d.FORMATS.items():
            board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt)
            keys=[s.key_for(r) for r in rr.itertuples()]
            groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
            prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
            n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS};weekly=s.weekly_records(raw,fmt)
            rooms={};states={};addweeks={}
            for seat in range(n):
                rng=np.random.default_rng(np.random.SeedSequence([20261218,y,n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                dr,_=s.full_draft(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
                room=[[keys[i] for i in team] for team in dr];rooms[seat]=room
                actual=initial[initial.season.eq(y)&initial.format.eq(fmt_name)&initial.seat.eq(seat+1)].iloc[0].roster.split("|")
                if room[seat]!=actual:raise ValueError("Initial roster mismatch")
                checks+=1
                for p in POLICIES:
                    states[(seat,p)]=list(room[seat]);addweeks[(seat,p)]={}
            history=defaultdict(list);usage=defaultdict(list)
            for w in range(1,s.WEEKS+1):
                base=s.forecasts(prior,groups,history,w);role=acquisition_values(base,groups,usage)
                first=min(t for (wk,_),t in game.items() if wk==w)
                cutoff=waiver_cutoff(first)
                enabled=True
                if w>1:
                    last=max(t for (wk,_),t in game.items() if wk==w-1)
                    # No use of previous-week results if Wednesday cutoff
                    # does not permit game completion (conservative six hours).
                    if last+pd.Timedelta(hours=6)>cutoff:enabled=False;skipped.append((y,fmt_name,w))
                    if last+pd.Timedelta(hours=6)>first-l.MARGIN:raise ValueError("Previous week overlapping lineup cutoff")
                prev_r={k:v for k,v in roster.items() if k[0]<w}
                prev_t={k:v for k,v in prior_team.items() if k[0]<w}
                assert all(k[0]<w for k in prev_r) and all(k[0]<w for k in prev_t)
                reports={p:r for (wk,p),r in report.items() if wk==w}
                tw={p:l.eligible_team(w,p,prev_r,prev_t,game,reports.get(p),cutoff,events) for p in groups}
                tl={p:l.eligible_team(w,p,prev_r,prev_t,game,reports.get(p),first,events) for p in groups}
                # Both managers get identical schedule horizon and timestamp
                # filtered injury report; future injury not guessed.
                horizon=[]
                for j in range(w,min(w+3,s.WEEKS+1)):
                    block={p for p,t in tw.items() if t is not None and (j,t) not in sched}
                    if j==w:
                        block|={p for p,r in reports.items() if p in tw and r[1]=="out" and r[2]<cutoff-l.MARGIN and r[0]==tw[p]}
                    horizon.append(block)
                for seat in range(n):
                    opp={p for i,r in enumerate(rooms[seat]) if i!=seat for p in r}
                    chosen={};team_bad=set()
                    for policy in POLICIES:
                        k=(seat,policy);before=list(states[k]);added=addweeks[k]
                        after,m=choose(before,opp,groups,base,role,history,usage,prior,added,w,fmt,horizon,tw,sched,policy,enabled)
                        assert not set(after)&opp and len(after)==len(before) and s.signature(after,groups,fmt)
                        states[k]=after
                        if m:
                            p,drop,gain,penalty,net=m
                            # Previous acquisitions may be reacquired; record
                            # churn and whether a drafted player was dropped.
                            moves.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=policy,add=p,drop=drop,
                                projected_gain=gain,retention_penalty=penalty,net_gain=net,reacquired=p in added,
                                dropped_recent=drop in added and w-added[drop]<=1,dropped_preseason=drop in prior,
                                prior_drop=prior.get(drop,0.),add_prior=prior.get(p,0.),add_base=base[p],add_role=role[p],
                                add_last2=float(np.mean([q[1] for q in history[p][-2:]])),same_group=groups[p]==groups[drop]))
                            added[p]=w
                        teammap={p:tl[p] for p in after}
                        # Same simple rolling forecast for all policies; new
                        # opportunity score influences *only* acquisition.
                        plan=l.plan(after,groups,base,fmt,teammap,game,w,reports,True)
                        chosen[policy]=plan["starters"]
                        # Outcome-side integrity guard, no effect on decision.
                        for p,t in teammap.items():
                            if t is None:continue
                            ot=prior_team.get((w,p));rt,rs=roster.get((w,p),(None,None))
                            if (ot and ot!=t) or (rt and rs in c.CONTRACTED and rt!=t):team_bad.add(p)
                        ledgers.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=policy,roster="|".join(after),
                                            starters="|".join(plan["starters"]),empty=len(l.slots(fmt))-len(plan["starters"]),
                                            moved=bool(m),late_swaps=plan["late_swaps"]))
                    bad=bool(team_bad);conflicts+=int(bad)
                    actual={tier:{} for tier in TIERS}
                    for p in {i for r in chosen.values() for i in r}:
                        k=(w,p)
                        if k not in outcache:
                            ob=k in out
                            ev=a.evidence(w,p,roster,snaps,cross,sched,True)
                            co,_=c.continuity(w,p,ev,roster,clubs,dates,cross,events)
                            il=c.out_label(w,p,ev,roster,inj,dates,cross)
                            original=oldev.get((y,w,p))
                            if original is not None:
                                if original!=(ob,ev,co,il):raise ValueError("Evidence replication mismatch")
                                replayed_ev+=1
                            outcache[k]=(ob,ev,co,il)
                            evlog.append(dict(season=y,week=w,pid=p,observed=ob,evidence=ev,continuity=co,injury=il))
                        ob,ev,co,il=outcache[k]
                        for tier in TIERS:
                            if ob:actual[tier][p]=out[k]
                            elif c.accept(tier,ev,co,il):actual[tier][p]=0.
                    for tier,points in actual.items():
                        for aa,bb in COMPS:
                            delta=s.paired_delta(chosen[aa],chosen[bb],points) if not bad else np.nan
                            pairs.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,tier=tier,arm=aa,reference=bb,
                                              delta=delta,changed=set(chosen[aa])!=set(chosen[bb]),team_conflict=bad))
                for p,(pos,score) in weekly.get(w,{}).items():
                    if p not in groups:groups[p]=pos
                    if groups[p]==pos:
                        history[p].append((w,score))
                        usage[p].append((w,*rawkey[(w,p)]))
            print("ACQUISITION_SEASON_COMPLETE",y,fmt_name,flush=True)
        # Separate post-season move diagnostic; never fed back into policies.
        # Three calendar weeks, not three games; do not count an unknown as 0.
        def future_value(w,p,tier):
            k=(w,p)
            if k in out:return out[k]
            if k not in outcache:
                ev=a.evidence(w,p,roster,snaps,cross,sched,True)
                co,_=c.continuity(w,p,ev,roster,clubs,dates,cross,events)
                il=c.out_label(w,p,ev,roster,inj,dates,cross)
                outcache[k]=(False,ev,co,il)
            _,ev,co,il=outcache[k]
            return 0. if c.accept(tier,ev,co,il) else np.nan
        for m in [q for q in moves if q["season"]==y and q["week"]<=s.WEEKS-2]:
            for tier in TIERS:
                aa=[future_value(w,m["add"],tier) for w in range(m["week"],m["week"]+3)]
                bb=[future_value(w,m["drop"],tier) for w in range(m["week"],m["week"]+3)]
                resolved=bool(np.isfinite(aa).all())
                move_followups.append(dict(season=y,format=m["format"],seat=m["seat"],week=m["week"],policy=m["policy"],tier=tier,
                       add=m["add"],drop=m["drop"],add_resolved=resolved,add_mean=float(np.mean(aa)),
                       breakout=bool(np.mean(aa)>=m["add_last2"]+3.) if resolved else None,
                       same_group=m["same_group"],same_group_delta=float(np.sum(aa)-np.sum(bb)) if m["same_group"] and resolved and np.isfinite(bb).all() else np.nan))
    assert checks==140
    f=pd.DataFrame(pairs);m=pd.DataFrame(moves);g=pd.DataFrame(ledgers)
    results,common=summarize(f)
    m.to_csv(OUT/"moves.csv",index=False);g.to_csv(OUT/"rosters.csv",index=False);f.to_csv(OUT/"paired.csv",index=False)
    pd.DataFrame(evlog).to_csv(OUT/"evidence.csv",index=False)
    follow=pd.DataFrame(move_followups);follow.to_csv(OUT/"move_followups.csv",index=False)
    follow_summary=[]
    for (tier,fmt,policy),q in follow.groupby(["tier","format","policy"]):
        known=q[q.add_resolved];same=q[q.same_group_delta.notna()]
        follow_summary.append(dict(tier=tier,format=fmt,policy=policy,attempts=len(q),add_resolved=len(known),
                           breakout_rate=float(known.breakout.mean()) if len(known) else np.nan,
                           add_mean=float(known.add_mean.mean()),same_group_resolved=len(same),same_group_delta=float(same.same_group_delta.mean())))
    diag=m.groupby(["format","policy"]).agg(moves=("add","size"),reacquisitions=("reacquired","sum"),recent_drops=("dropped_recent","sum"),
      drafted_drops=("dropped_preseason","sum"),mean_prior_drop=("prior_drop","mean"),mean_gain=("net_gain","mean")).reset_index().to_dict("records")
    rosterdiag=g.groupby(["format","policy"]).agg(weeks=("week","size"),empty=("empty","sum"),late_swaps=("late_swaps","sum")).reset_index().to_dict("records")
    report=clean(dict(experiment="FI-SEASON-005",status="EXPLORATORY_PERSISTENT_ACQUISITION",source_run=50346430938,
      initial_draft_exact_replays=checks,replayed_outcome_evidence=replayed_ev,seasons=list(range(2018,2025)),weeks=s.WEEKS,
      roster_week_states=len(g),paired_contrasts=len(f),team_conflict_scenario_weeks=conflicts,skipped_waiver_cutoffs=skipped,
      tests_passed=True,comparisons=results,common=common,moves=diag,roster_diagnostics=rosterdiag,move_followups=follow_summary,
      limits=["Synthetic draft rooms, same candidate initial draft for every arm, opponents retain drafted players; focal manager only makes at most one weekly acquisition. No opponent waiver competition, trades or FAAB.",
      "Wednesday noon Eastern cutoff with a 15-minute report margin and six-hour prior-game completion buffer; if overlap skip. Current historical report modifications not independently certified publication. Previous roster snapshots are retrospective.",
      "3-week planned lineup utility with schedule byes, 20% reserve credit, current dated OUT only; shared positional shortlist; minimum 1 projected PPR utility point/week.",
      "Opportunity signal: 65% two-game mean + 35% two-game minimum weighted carries/targets (QB attempts/carries), 25% blend with prior forecast, no fitting. Retention is soft cost: depressed preseason projection times .5*3/(3+recorded games), and .75 cost for one-week reversal.",
      "Same rolling baseline lineup selection for all policies, outcomes attached after decisions, current team disagreement excludes all comparisons for affected scenario-week.",
      "Post-decision three-calendar-week pickup diagnostic: add mean at least 3 PPR above two prior recorded games; same-position add/drop delta only when both fully resolved. Selected moving cohorts differ; not a causal comparison.",
      "2025 timestamp absent, eight and twelve team shallow benches; recorded and inferred/sensitivity outcome tiers separate, no official game-day inactive verification. Reused seasons, no independent ESPN or production superiority."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("COMMON",json.dumps(common),flush=True)

if __name__=="__main__":main()
