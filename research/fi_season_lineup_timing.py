"""FI-SEASON-004: paired kickoff-aware lineup policies on frozen managed rosters.

Historical modification timestamps are retrospective, not independent proof
of publication. No same-week stats/roster observations are decision inputs.
"""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_replay as s
import fi_season_availability as a
import fi_season_continuity as c
import fi_season_continuity_v2 as v2
from fi_draft_baseline import clean

OUT=Path("fi_season_lineup_timing")
CONT=Path("fi_season_continuity_v2")
MANIFEST=Path("data/fi_draft_research/season-continuity-v2-run-50346430938-1.json")
ROSTER_ARMS=("adp_waiver","adaptive_waiver")
POLICIES=("blind","week_lock","rolling_baseline","rolling_component")
COMPS=(("week_lock","blind"),("rolling_baseline","week_lock"),("rolling_component","rolling_baseline"),("rolling_component","blind"))
TIERS=("recorded","continuity_bye","dual_report_sensitivity","extended_sensitivity")
MARGIN=pd.Timedelta(minutes=15)
COMP_FIELDS=("attempts","carries","targets","passing_yards","passing_tds","passing_interceptions","rushing_yards","rushing_tds","receptions","receiving_yards","receiving_tds","fumbles_lost_total","fantasy_points_ppr")

def component(h,pos):
    """Previously fixed FI-LINEUP-002 shrinkage components, no current stats."""
    recent=h.tail(8);weights=.82**np.arange(len(recent)-1,-1,-1)
    c0=np.average(recent.carries,weights=weights);ca=h.carries.sum()
    fum=2*h.fumbles_lost_total.mean()
    if pos=="QB":
        base=np.average(recent.fantasy_points_ppr,weights=weights)
        at=h.attempts.sum();att=np.average(recent.attempts,weights=weights)
        val=att*((h.passing_yards.sum()+700)/(at+100)/25+4*(h.passing_tds.sum()+4.5)/(at+100)-2*(h.passing_interceptions.sum()+2.5)/(at+100))
        val+=c0*((h.rushing_yards.sum()+80)/(ca+20)/10+6*(h.rushing_tds.sum()+.7)/(ca+20))-fum
    else:
        base=(recent if pos=="TE" else h).fantasy_points_ppr.mean()
        ta=h.targets.sum();t=np.average(recent.targets,weights=weights)
        catch=(h.receptions.sum()+30*{"RB":.75,"WR":.65,"TE":.70}[pos])/(ta+30)
        yr=(h.receiving_yards.sum()+30*{"RB":5.5,"WR":8,"TE":7}[pos])/(ta+30)
        td=(h.receiving_tds.sum()+1.35)/(ta+30)
        val=c0*((h.rushing_yards.sum()+120)/(ca+30)/10+6*(h.rushing_tds.sum()+.9)/(ca+30))+t*(catch+yr/10+6*td)-fum
    return float(.5*(base+val))

def slots(fmt):
    return [(p,i) for p,n in fmt["required"].items() for i in range(n)]+[("FLEX",i) for i in range(fmt["flex"])]

def optimize(roster,groups,values,fmt,locked,expired,blocked,when):
    """Complete legal lineup, preserving fixed previously locked slots.
    Fill mandatory position slots then best flex among the remaining players.
    If a FLEX and same-position starter can swap, put later lock in FLEX.
    Empty slots are explicit, not fantasy players."""
    result=dict(locked)
    used={p for p in locked.values() if p is not None}
    available=set(roster)-used-set(expired)-set(blocked)
    def order(p):return (-values[p],p)
    for sl in slots(fmt):
        if sl in result:continue
        pos=sl[0]
        candidates=[p for p in available if groups[p]==pos or (pos=="FLEX" and groups[p]!="QB")]
        p=min(candidates,key=order) if candidates else None
        result[sl]=p
        if p is not None:available.remove(p)
    for sl in slots(fmt):
        p=result[sl]
        if sl[0]!="FLEX" or sl in locked or p is None:continue
        choices=[k for k,q in result.items() if k[0]==groups[p] and k not in locked and q is not None and when[q]>when[p]]
        if choices:
            k=max(choices,key=lambda k:(when[result[k]],k))
            result[sl],result[k]=result[k],p
    chosen=[p for p in result.values() if p is not None]
    assert len(set(chosen))==len(chosen) and set(chosen)<=set(roster)
    assert all(result[sl]==p for sl,p in locked.items())
    assert all(p is None or groups[p]==sl[0] or (sl[0]=="FLEX" and groups[p]!="QB") for sl,p in result.items())
    return result

def eligible_team(w,p,prev_roster,prev_week,game,report,first,trade_events):
    """Decision date only: previous completed week roster or known dated report.
    A previous-week bye allows carry-forward from the preceding played week.
    A trade during the gap invalidates stale club inference."""
    t,status=prev_roster.get((w-1,p),(None,None))
    if status not in c.CONTRACTED:t=None
    prev=prev_week.get((w-1,p))
    if t and prev and prev!=t:t=None
    if not t and prev:t=prev
    if not t and w>=3:
        q=prev_week.get((w-2,p))
        if q and (w-1,q) not in game:t=q
    if t:
        first_day=first.tz_convert("America/New_York").tz_localize(None).normalize()
        # Dates lack time of day; only prior-calendar-day documented moves.
        if any(pd.isna(dt) or first_day-pd.Timedelta(days=9)<=dt<first_day for dt in trade_events.get(p,[])):t=None
    if report and report[2]<first-MARGIN:
        t=report[0]  # exact report team, observed before initial decision
    return t

def plan(roster,groups,values,fmt,teammap,game,w,reports,rolling):
    times=sorted({v for (wk,t),v in game.items() if wk==w})
    first=times[0]
    bye={p for p in roster if teammap[p] is not None and (w,teammap[p]) not in game}
    when={p:game.get((w,teammap[p]),first) for p in roster}
    expired=set();locked={};last=None;late_swaps=0;blocked_out=set()
    for dt in times if rolling else [first]:
        cutoff=dt-MARGIN
        out={p for p in roster if p in reports and reports[p][1]=="out" and reports[p][2]<cutoff
             and teammap[p] is not None and reports[p][0]==teammap[p]}
        blocked_out|=out
        line=optimize(roster,groups,values,fmt,locked,expired,bye|out,when)
        if last is not None:
            late_swaps+=len(set(p for p in last.values() if p)-set(p for p in line.values() if p))
        last=line
        if not rolling:return dict(starters=tuple(p for p in line.values() if p),bye=bye,out=blocked_out,late_swaps=0,slots=line)
        due={p for p in roster if when[p]==dt}
        for sl,p in line.items():
            if p in due:
                assert p not in expired
                locked[sl]=p
        expired|=due
    starters=tuple(p for p in locked.values() if p is not None)
    assert len(set(starters))==len(starters)
    return dict(starters=starters,bye=bye,out=blocked_out,late_swaps=late_swaps,slots=locked)

def self_test():
    fmt={"required":{"QB":1,"RB":1},"flex":1}
    groups={"q":"QB","a":"RB","b":"RB","c":"RB"}
    roster=list(groups)
    values={"q":9,"a":10,"b":8,"c":7}
    f=pd.Timestamp("2024-10-03T23:00Z");l=pd.Timestamp("2024-10-06T17:00Z")
    game={(1,"A"):f,(1,"B"):l}
    teammap={"q":"A","a":"B","b":"A","c":"B"}
    rep={"a":("B","out",l-pd.Timedelta(hours=1))}
    first=plan(roster,groups,values,fmt,teammap,game,1,rep,False)
    late=plan(roster,groups,values,fmt,teammap,game,1,rep,True)
    assert "a" in first["starters"] and "a" not in late["starters"] and "c" in late["starters"] and "b" in late["starters"]
    # The Thursday bench cannot be promoted after kickoff.
    values2={"q":9,"a":10,"b":2,"c":7}
    late2=plan(roster,groups,values2,fmt,teammap,game,1,rep,True)
    assert "b" not in late2["starters"] and len(late2["starters"])==2
    post={"a":("B","out",l+pd.Timedelta(minutes=1))}
    assert "a" in plan(roster,groups,values,fmt,teammap,game,1,post,True)["starters"]
    bye={"q":"A","a":"ZZ","b":"A","c":"B"}
    assert "a" not in plan(roster,groups,values,fmt,bye,game,1,{},True)["starters"]
    print("KICKOFF_LOCK_TESTS_PASS",flush=True)

def stat_team(raw):
    col=next((x for x in ("team","recent_team") if x in raw),None)
    if col is None:raise ValueError("Missing team field")
    return {(int(r.week),str(r.player_id)):a.team(getattr(r,col)) for r in raw.itertuples()}

def recorded_outcomes(raw):
    return {(int(r.week),str(r.player_id)):float(r.fantasy_points_ppr) for r in raw.itertuples()}

def audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross):
    yprev=next(q for q in prev["sources"] if q["season"]==y)
    ycont=next(q for q in cont["source_audit"] if q["season"]==y)
    rp=c.PREV/"raw"/f"roster_{y}.csv";sp=c.PREV/"raw"/f"snap_{y}.csv";ip=CONT/"raw"/f"injuries_{y}.csv"
    for p,receipt in [(rp,yprev["roster"]),(sp,yprev["snap"]),(ip,ycont["injury"])]:
        if c.digest(p)!=receipt["sha256"]:raise ValueError("Input receipt "+str(p))
    rr=pd.read_csv(rp,low_memory=False);roster,clubs=c.roster_data(rr,y,universe)
    schedule_games=a.schedule_index(schedule,y);dates=c.game_dates(schedule,y)
    raw_snap=pd.read_csv(sp,low_memory=False)
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    snap_ids=set(x.loc[x.gsis_id.isin(universe),"pfr_id"])
    snaps,scross,_=a.snap_index(raw_snap[raw_snap.pfr_player_id.isin(snap_ids)],master,y,schedule_games)
    assert scross==cross
    injraw=pd.read_csv(ip,low_memory=False);inj,_=v2.injury_index(injraw,y)
    game,_=v2.kickoff_index(schedule,y)
    v2.OUT=OUT
    # Rebuild exact timestamp audit from captured raw, not trusting a derived CSV.
    audit=v2.timestamp_audit(injraw,y,schedule)
    expected=next(q for q in cont["timestamp_audit"] if q["season"]==y)
    if audit!=expected:raise ValueError("Historical timestamp audit mismatch")
    timestamp=pd.read_csv(OUT/f"timestamp_audit_{y}.csv",dtype={"pid":str},keep_default_na=False)
    timestamp["modified"]=pd.to_datetime(timestamp.modified,utc=True)
    report={(int(r.week),r.pid):(r.team,r.status,r.modified) for r in timestamp.itertuples()}
    # Outcome access happens only after lineups are selected. Current roster
    # must not be passed to the decision engine except previous-week slice.
    return roster,clubs,snaps,inj,game,schedule_games,dates,report

def metrics(frame):
    results=[]
    for (tier,fmt,roster_arm,arm,ref),g in frame.groupby(["tier","format","roster_arm","arm","reference"]):
        valid=g[g.delta.notna()];changed=valid[valid.changed]
        annual=valid.groupby("season").delta.mean()
        whole=g.groupby(["season","seat"]).delta.agg(["count","sum"])
        whole=whole[whole["count"].eq(s.WEEKS)]
        results.append(dict(tier=tier,format=fmt,roster_arm=roster_arm,arm=arm,reference=ref,
            attempts=len(g),resolved=len(valid),changed_resolved=len(changed),mean_delta=float(valid.delta.mean()),
            changed_mean=float(changed.delta.mean()),wins=int(valid.delta.gt(1e-8).sum()),losses=int(valid.delta.lt(-1e-8).sum()),
            years_positive=int(annual.gt(0).sum()),years=int(len(annual)),by_year=annual.to_dict(),
            complete_scenarios=len(whole),complete_mean_delta=float(whole["sum"].mean())))
    # Common support for all lineup policies within identical frozen roster.
    common=[]
    for (tier,fmt,ra),g in frame.groupby(["tier","format","roster_arm"]):
        p=g.pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta").dropna()
        common.append(dict(tier=tier,format=fmt,roster_arm=ra,n=len(p),means=[dict(arm=x,reference=y,mean=float(p[(x,y)].mean())) for x,y in COMPS]))
    return results,common

def main():
    self_test();OUT.mkdir(exist_ok=True)
    cont=json.loads(MANIFEST.read_text())
    if cont!=json.loads((CONT/"summary.json").read_text()):raise ValueError("Continuity manifest mismatch")
    prev=json.loads(c.PREV_MANIFEST.read_text())
    if prev!=json.loads((c.PREV/"summary.json").read_text()):raise ValueError("Availability manifest mismatch")
    original=json.loads(a.ORIGINAL.read_text())
    if original!=json.loads((a.FROZEN/"summary.json").read_text()):raise ValueError("Original manifest mismatch")
    log=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False)
    log=log[log.season.lt(2025)&log.arm.isin(ROSTER_ARMS)].copy()
    assert len(log)==3920 and not log.duplicated(a.KEY).any()
    old_manifest=json.loads((s.d.OLD/"summary.json").read_text())
    sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv"
    a.verify_file(sp,old_manifest);a.verify_file(mp,old_manifest)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    role=json.loads(c.ROLE_MANIFEST.read_text())
    if role!=json.loads((c.ROLE/"summary.json").read_text()) or c.digest(c.ROLE/"trades.csv")!=role["receipts"]["trades.csv"]["sha256"]:raise ValueError("Trade receipt")
    events,cross,_=c.trades(pd.read_csv(c.ROLE/"trades.csv",low_memory=False),master)
    z=s.d.verified_inputs()
    historical=pd.read_csv(CONT/"continuity_evidence.csv",dtype={"pid":str})
    evidence_old={(int(r.season),int(r.week),r.pid):(bool(r.observed),r.previous_evidence,r.continuity,r.injury) for r in historical.itertuples()}
    pairs=[];ledgers=[];evidence_log=[];replay=0;known_team_players=0;all_players=0;bad_weeks=0;evidence_replicated=0
    for y in range(2018,2025):
        raw=s.load_weeks(y).sort_values(["week","player_id"])
        if not set(COMP_FIELDS).issubset(raw):raise ValueError("Missing component fields "+str(set(COMP_FIELDS)-set(raw)))
        for k in COMP_FIELDS:raw[k]=pd.to_numeric(raw[k],errors="coerce")
        if not np.isfinite(raw[list(COMP_FIELDS)].to_numpy()).all():raise ValueError("Nonfinite component inputs")
        yl=log[log.season.eq(y)]
        universe={p for roster in yl.roster for p in roster.split("|")}
        roster,clubs,snaps,inj,game,schedule_games,dates,report=audit_sources(prev,cont,y,master,schedule,universe,raw,events,cross)
        teams=stat_team(raw);out=recorded_outcomes(raw)
        player_hist={str(p):g for p,g in raw.groupby("player_id")}
        outcome_cache={};component_cache={}
        for fmt_name,fmt in s.d.FORMATS.items():
            board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt)
            keys=[s.key_for(r) for r in rr.itertuples()]
            groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
            prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
            history=defaultdict(list);weekly=s.weekly_records(raw,fmt)
            pos0={k:rr.position.iloc[i] for i,k in enumerate(keys)}
            for w in range(1,s.WEEKS+1):
                vals=s.forecasts(prior,groups,history,w)
                cand=dict(vals)
                active_pool={p for st in yl.loc[yl.format.eq(fmt_name)&yl.week.eq(w),"roster"] for p in st.split("|")}
                for p in active_pool:
                    h=player_hist.get(p)
                    if h is None:continue
                    h=h[h.week.lt(w)]
                    if len(h)<3:continue
                    pos=pos0.get(p,h.position.iloc[-1])
                    assert h.week.max()<w
                    ck=(w,p,pos)
                    if ck not in component_cache:component_cache[ck]=component(h,pos)
                    cv=component_cache[ck]
                    # Fixed equal blend with baseline; no test-year fitting.
                    cand[p]=.5*(vals[p]+cv)
                first=min(t for (wk,_),t in game.items() if wk==w)
                # Only older completed-week team rows exposed to mapping.
                prev_r={k:v for k,v in roster.items() if k[0]<w}
                prev_t={k:v for k,v in teams.items() if k[0]<w}
                assert all(k[0]<w for k in prev_r) and all(k[0]<w for k in prev_t)
                reports={p:r for (wk,p),r in report.items() if wk==w}
                for r in yl[yl.format.eq(fmt_name)&yl.week.eq(w)].itertuples():
                    ids=r.roster.split("|");expected=r.starters.split("|")
                    if not s.signature(ids,groups,fmt):raise ValueError("Bad frozen roster")
                    blind=s.lineup(ids,groups,vals,fmt)
                    if set(blind)!=set(expected):raise ValueError("Frozen blind replay mismatch")
                    replay+=1
                    tmap={p:eligible_team(w,p,prev_r,prev_t,game,reports.get(p),first,events) for p in ids}
                    all_players+=len(ids);known_team_players+=sum(t is not None for t in tmap.values())
                    decisions={"blind":dict(starters=tuple(blind),bye=set(),out=set(),late_swaps=0)}
                    for name,v,rolling in [("week_lock",vals,False),("rolling_baseline",vals,True),("rolling_component",cand,True)]:
                        decisions[name]=plan(ids,groups,v,fmt,tmap,game,w,reports,rolling)
                    # Retrospective safety check on roster, not a decision input:
                    # discard contrasts if a known club guess contradicts a
                    # recorded current-game team or unambiguous current roster.
                    conflicts=[]
                    for p,t in tmap.items():
                        if t is None:continue
                        ot=teams.get((w,p))
                        rt,rs=roster.get((w,p),(None,None))
                        if (ot and ot!=t) or (rt and rs in c.CONTRACTED and rt!=t):conflicts.append(p)
                    bad=bool(conflicts);bad_weeks+=int(bad)
                    all_selected={p for d in decisions.values() for p in d["starters"]}
                    outcome={tier:{} for tier in TIERS}
                    for p in all_selected:
                        k=(w,p)
                        if k not in outcome_cache:
                            ob=k in out
                            ev=a.evidence(w,p,roster,snaps,cross,schedule_games,True)
                            co,_=c.continuity(w,p,ev,roster,clubs,dates,cross,events)
                            il=c.out_label(w,p,ev,roster,inj,dates,cross)
                            found=evidence_old.get((y,w,p))
                            if found is not None:
                                if found!=(ob,ev,co,il):raise ValueError("Old outcome evidence mismatch")
                                evidence_replicated+=1
                            outcome_cache[k]=(ob,ev,co,il)
                            evidence_log.append(dict(season=y,week=w,pid=p,observed=ob,evidence=ev,continuity=co,injury=il))
                        ob,ev,co,il=outcome_cache[k]
                        for tier in TIERS:
                            if ob:outcome[tier][p]=out[k]
                            elif c.accept(tier,ev,co,il):outcome[tier][p]=0.
                    base=dict(season=y,format=fmt_name,seat=r.seat,roster_arm=r.arm,week=w,team_conflict=bad)
                    for name,q in decisions.items():
                        ledgers.append(dict(**base,policy=name,starters="|".join(q["starters"]),roster=r.roster,
                                            known_byes=len(q["bye"]),dated_out=len(q["out"]),late_swaps=q["late_swaps"],
                                            empty=len(slots(fmt))-len(q["starters"])))
                    for tier,actual in outcome.items():
                        for m,b in COMPS:
                            aa=decisions[m]["starters"];bb=decisions[b]["starters"]
                            delta=s.paired_delta(aa,bb,actual) if not bad else np.nan
                            pairs.append(dict(**base,tier=tier,arm=m,reference=b,delta=delta,changed=set(aa)!=set(bb)))
                for p,(pos,score) in weekly.get(w,{}).items():
                    if p not in groups:groups[p]=pos
                    if groups[p]==pos:history[p].append((w,score))
        print("TIMING_SEASON_COMPLETE",y,flush=True)
    assert replay==len(log)==3920
    f=pd.DataFrame(pairs);l=pd.DataFrame(ledgers)
    r,common=metrics(f)
    l.to_csv(OUT/"lineups.csv",index=False);f.to_csv(OUT/"paired.csv",index=False);pd.DataFrame(evidence_log).to_csv(OUT/"outcome_evidence.csv",index=False)
    diag=l.groupby(["format","roster_arm","policy"]).agg(weeks=("week","size"),empty=("empty","sum"),late_swaps=("late_swaps","sum"),bye_flags=("known_byes","sum"),dated_out_flags=("dated_out","sum")).reset_index().to_dict("records")
    report=clean(dict(experiment="FI-SEASON-004",status="EXPLORATORY_TIMING_AWARE_FIXED_ROSTERS",
        source_run=50346430938,years=list(range(2018,2025)),source_frozen_roster_weeks=len(log),
        blind_lineup_exact_replays=replay,prior_evidence_exact_replays=evidence_replicated,
        historical_team_guess_coverage=known_team_players/all_players,team_conflict_weeks_excluded=bad_weeks,
        tests_passed=True,comparisons=r,common=common,lineup_diagnostics=diag,
        limits=["2018–24 only; 2025 excluded because report timestamps absent. Retrospective modified times not independently certified publication.",
        "Same frozen managed rosters across paired lineup policies; no new waiver or trade decisions. Historical synthetic shallow rosters, no opponent transactions.",
        "Team guess previous completed-week roster/record, dated current report before first kickoff, earlier recorded team across bye; unknown locks at first kickoff. Conflicting current team diagnosed afterwards and excluded from comparisons.",
        "All participants in same kickoff group lock simultaneously. No same-week results used for forecasts. Explicit unfilled slots score zero; unrecorded player outcomes remain unresolved except declared evidence tiers.",
        "Opportunity model fixed historical FI-LINEUP-002 components with 50/50 baseline blend; reused seasons, no independent or production/ESPN validation.",
        "Continuity and injury outcome reconciliation is retrospective, sensitivity tiers not officially verified inactive lists. Common sample may be selected by outcome coverage."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("METRICS",json.dumps(report["common"]),flush=True)

if __name__=="__main__":main()
