"""FI-EDGE-003: competitive acquisition replay of frozen FI-EDGE-001 probabilities.
Synthetic ownership, no live/actual league performance claims. No current-week
reports/rosters, injuries or outcomes used by managers. All policy knobs fixed.
"""
import argparse,copy,json,os
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
import fi_breakout_frontier as f
import fi_season_competitive as comp
import fi_season_replay as s
import fi_season_acquisition as aq
import fi_season_lineup_timing as l

ARMS=("recent_value","opportunity_value","market_watch","role_watch")
COMPS=(("opportunity_value","recent_value"),("market_watch","opportunity_value"),
       ("role_watch","opportunity_value"),("role_watch","market_watch"),("role_watch","recent_value"))
YEARS=range(2021,2026); WEEKS=range(1,15); EVAL=range(5,15)
RULES=dict(gate=.15,top_per_pos=1,short_per_model_pos=3,bonus=.75,min_gain=1.,claim_cost=.5,reversal_cost=.75,
           max_claims=3,seed=20261218,bench_weight=.2)
assert comp.WATCH_BONUS==RULES["bonus"] and comp.MIN_GAIN==RULES["min_gain"] and comp.DROP_COST==RULES["claim_cost"]
assert comp.REVERSAL_COST==RULES["reversal_cost"] and comp.MAX_CLAIMS==RULES["max_claims"] and aq.BENCH_WEIGHT==RULES["bench_weight"]

def load_scores(root):
    p=root/"fi_breakout_frontier";j=json.loads((p/"summary.json").read_text())
    assert j["experiment"]=="FI-EDGE-001" and j["mutation_pass"]
    assert f.sha(p/"scored.csv.gz")==j["file_sha"]["scored.csv.gz"]
    a=pd.read_csv(p/"scored.csv.gz");a=a[a.cohort.eq("emerging")].copy()
    assert len(a)==7452 and not a.duplicated(["season","week","pid"]).any()
    assert a.max_source_week.lt(a.week).all()
    assert all(max(x["train_years"])<x["season"] for x in j["fits"])
    # Select only allowed input fields; actual/upcoming outcomes never reach manager.
    a=a[["season","week","pid","position","market_recent","role","cutoff"]]
    return {(y,w):{r.pid:(r.position,r.market_recent,r.role,r.cutoff) for r in g.itertuples()} for (y,w),g in a.groupby(["season","week"])},j["file_sha"]["scored.csv.gz"]

def rank_watch(free,score):
    union=set();signals={}
    for idx,arm in [(1,"market_watch"),(2,"role_watch")]:
        chosen=set()
        for pos in f.POS:
            q=sorted((p for p in free if p in score and score[p][0]==pos),key=lambda p:(-score[p][idx],p))
            union.update(q[:RULES["short_per_model_pos"]])
            chosen.update(p for p in q[:RULES["top_per_pos"]] if score[p][idx]>=RULES["gate"])
        signals[arm]=chosen
    return union,signals

def init(room):return dict(teams=copy.deepcopy(room),added=[{} for _ in room])

def transact(state,ctx,base_ctx,score,arm,focal,priority,enabled,cache):
    room=state["teams"];owned={p for roster in room for p in roster}
    assert len(owned)==sum(map(len,room))
    free=ctx.eligible-owned
    extra,signals=rank_watch(free,score) if enabled else (set(),{"market_watch":set(),"role_watch":set()})
    short=ctx.shortlist(free,extra) if enabled else []
    claims=[]
    for i,r in enumerate(room):
        # All opponents use the SAME recent utility rule in ALL worlds.
        which=arm if i==focal else "recent_value"
        bonus=signals.get(which,set())
        current_ctx=base_ctx if which=="recent_value" else ctx
        # Claim generation uses only predecision data; cache all week-identical inputs.
        recent=tuple(sorted(p for p in r if state["added"][i].get(p,-100)>=ctx.w-1))
        k=(tuple(r),tuple(short),which,tuple(sorted(bonus)),recent)
        if k not in cache:
            cache[k]=current_ctx.claims(r,short,"watch_now" if bonus else "cost_watch_only",state["added"][i],bonus) if enabled else []
        claims.append(cache[k])
    result,won=comp.settle(room,claims,priority,free)
    for i,r in enumerate(result):
        assert len(r)==len(room[i]) and s.signature(r,{p:ctx.positions[ctx.group[ctx.idx[p]]] for p in r},ctx.fmt)
        if i in won:state["added"][i][won[i]["add"]]=ctx.w
    state["teams"]=result
    log=[]
    for i,row in enumerate(claims):
        m=won.get(i,{})
        log.append(dict(manager=i+1,focal=i==focal,priority=priority.index(i)+1,free=len(free),scored_free=sum(p in score for p in free),
          claims=len(row),submitted="|".join(x["add"]+":"+x["drop"] for x in row),first_lost=bool(row and (not m or m["rank"]>1)),
          add=m.get("add",""),drop=m.get("drop",""),rank=m.get("rank",0),gain=m.get("gain",0.),raw=m.get("raw",0.),
          cost=m.get("cost",0.),bonus=m.get("bonus",0.),qualified_market=len(signals["market_watch"]),qualified_role=len(signals["role_watch"])))
    return log

def recent_team(hist,p,w,game):
    rows=hist.get(p,[])
    if not rows:return None
    last,t=rows[-1]
    return t if last==w-1 or (last==w-2 and (w-1,t) not in game) else None

def selected(roster,groups,base,fmt,team,w,game):
    first=min(t for (wk,tm),t in game.items() if wk==w)
    blocked={p for p in roster if team[p] is not None and (w,team[p]) not in game}
    when={p:game.get((w,team[p]),first) for p in roster}
    # One common decision at first kickoff; no in-week news or current stats.
    out=l.optimize(roster,groups,base,fmt,{},set(),blocked,when)
    return tuple(p for p in out.values() if p is not None)

def self_test():
    comp.self_test()
    score={"a":("RB",.20,.10,"x"),"b":("RB",.10,.25,"x"),"c":("RB",.99,.99,"x")}
    extra,signals=rank_watch({"a","b"},score)
    assert extra=={"a","b"} and signals=={"market_watch":{"a"},"role_watch":{"b"}}
    assert recent_team({"a":[(4,"A")]},"a",6,{(5,"B"):1})=="A"
    assert recent_team({"a":[(4,"A")]},"a",6,{(5,"A"):1}) is None
    # Shared unresolved starter cancels; different unresolved starter does not.
    assert s.paired_delta(["a","b"],["a","c"],{"b":7.,"c":3.})==4.
    assert np.isnan(s.paired_delta(["a","b"],["a","c"],{"b":7.}))
    print("FI_EDGE_003_TESTS_PASS",flush=True)

def summarize(pairs,claims,rosters,pickups):
    metrics=[];common=[];diags=[];follow=[]
    for (tier,fmt,arm,ref),g in pairs.groupby(["tier","format","arm","reference"]):
        for scope,h in [("2021-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)]),("all",g)]:
            q=h[h.delta.notna()];full=q.groupby(["season","seat"]).delta.agg(["size","sum"]);full=full[full["size"].eq(len(EVAL))]
            # Coverage and exact points on matched starter differences, not full league points.
            metrics.append(dict(tier=tier,format=fmt,arm=arm,reference=ref,scope=scope,n=len(h),resolved=len(q),
                mean=float(q.delta.mean()),net_resolved=float(q.delta.sum()),changed=int(h.changed.sum()),changed_resolved=int(q.changed.sum()),
                positive=int(q.delta.gt(1e-8).sum()),negative=int(q.delta.lt(-1e-8).sum()),by_year=q.groupby("season").delta.mean().to_dict(),
                complete_rooms=len(full),complete_mean_delta=float(full["sum"].mean())))
    for (tier,fmt),g in pairs.groupby(["tier","format"]):
        for scope,h in [("2021-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)]),("all",g)]:
            wide=h.pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta").dropna()
            common.append(dict(tier=tier,format=fmt,scope=scope,n=len(wide),total=h[["season","seat","week"]].drop_duplicates().shape[0],
                means=[dict(arm=aa,reference=bb,mean=float(wide[(aa,bb)].mean())) for aa,bb in COMPS]))
    for (fmt,arm),g in claims[claims.focal & claims.enabled].groupby(["format","policy"]):
        for scope,h in [("2021-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)])]:
            diags.append(dict(format=fmt,policy=arm,scope=scope,weeks=len(h),submitted=int(h.claims.gt(0).sum()),moves=int(h["rank"].gt(0).sum()),
                lost_first=int(h.first_lost.sum()),bonus_moves=int(h.bonus.gt(0).sum()),market_signal_weeks=int(h.qualified_market.gt(0).sum()),
                role_signal_weeks=int(h.qualified_role.gt(0).sum()),mean_free=float(h.free.mean()),mean_scored_free=float(h.scored_free.mean())))
    for (fmt,arm),g in pickups.groupby(["format","policy"]):
        for scope,h in [("2021-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)])]:
            for qlabel,q in [("all",h),("bonus",h[h.bonus.gt(0)])]:
                follow.append(dict(format=fmt,policy=arm,scope=scope,subset=qlabel,moves=len(q),started_next3=int(q.started_weeks.gt(0).sum()),
                    known_start_points=float(q.known_started_points.sum()),unknown_starts=int(q.unknown_starts.sum()),skill_moves=int(q.skill.sum()),
                    documented=int(q.documented.sum()),unresolved=int(q.unresolved.sum())))
    return metrics,common,diags,follow

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_waiver_edge_replay");a=ap.parse_args()
    root=Path(a.source).resolve();out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(root)
    self_test();scoremap,score_sha=load_scores(root)
    old=Path("fi_draft_research");manifest=json.loads((old/"summary.json").read_text())
    assert f.sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert f.sha(old/"schedule.csv")==manifest["receipts"]["schedule.csv"]["sha256"]
    sched=pd.read_csv(old/"schedule.csv",low_memory=False);z=s.d.verified_inputs()
    pairlog=[];claimlog=[];rosterlog=[];pickups=[];draft_checks=0;skips=[]
    for y in YEARS:
        raw=s.load_weeks(y);game,first=f.v2.kickoff_index(sched,y)
        outpts={(int(r.week),str(r.player_id)):float(r.fantasy_points_ppr) for r in raw.itertuples()}
        rawkey={(int(r.week),str(r.player_id)):(float(r.attempts),float(r.carries),float(r.targets)) for r in raw.itertuples()}
        rawteam={(int(r.week),str(r.player_id)):f.team(r.team) for r in raw.itertuples()}
        rawpos={str(r.player_id):r.position for r in raw.itertuples()}
        assert all(np.isfinite(v).all() and min(v)>=0 for v in rawkey.values())
        # Evaluation-only missing-record sensitivity: two observed neighbors
        # on same team, no scheduled game in the gap. Not verified active roster.
        def actual(w,p,tier):
            if (w,p) in outpts:return outpts[(w,p)]
            t0=rawteam.get((w-1,p));t1=rawteam.get((w+1,p))
            if tier=="inferred_bye" and t0 and t0==t1 and (w,t0) not in game:return 0.
            return np.nan
        for fmt_name,fmt in s.d.FORMATS.items():
            board,rr,_=s.d.make_board(z[z.season.eq(y)],fmt)
            keys=[s.key_for(r) for r in rr.itertuples()]
            groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
            assert len(groups)==len(keys)
            prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
            n=fmt["teams"];repls={m:s.d.replacement(board,fmt,m) for m in s.d.FIELDS};warm={};states={}
            for seat in range(n):
                rng=np.random.default_rng(np.random.SeedSequence([RULES["seed"],y,n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                draft,_=s.full_draft(board,fmt,seat,noise,"market_value" if n==8 else "starter_scarcity",repls)
                room=[[keys[i] for i in team] for team in draft]
                assert len({p for r in room for p in r})==sum(map(len,room))
                warm[seat]=init(room);draft_checks+=1
            weekly=s.weekly_records(raw,fmt);history=defaultdict(list);usage=defaultdict(list);teamhist=defaultdict(list);by_starter={}
            focalmoves=[]
            for w in WEEKS:
                enabled=3<=w<=12
                cut=aq.waiver_cutoff(first[w])
                if w>1:
                    last=max(t for (wk,_),t in game.items() if wk==w-1)
                    if last+pd.Timedelta(hours=6)>cut:
                        enabled=False;skips.append((y,fmt_name,w))
                    assert last+pd.Timedelta(hours=6)<=first[w]-l.MARGIN
                base=s.forecasts(prior,groups,history,w);role=aq.acquisition_values(base,groups,usage)
                assert all(not h or h[-1][0]<w for h in history.values())
                team={p:recent_team(teamhist,p,w,game) for p in groups}
                horizon=[{p for p,t in team.items() if t is not None and (j,t) not in game} for j in range(w,min(w+3,15))]
                eligible={p for p,h in history.items() if len(h)>=2 and (h[-1][0]==w-1 or (h[-1][0]==w-2 and team[p] is not None and (w-1,team[p]) not in game))}
                scores=scoremap.get((y,w),{})
                assert all(pd.Timestamp(v[3])==cut for v in scores.values())
                if w==5:
                    for seat in range(n):
                        for arm in ARMS:states[(seat,arm)]=copy.deepcopy(warm[seat])
                ctx=comp.Week(groups,base,role,fmt,horizon,eligible,{},w)
                base_ctx=comp.Week(groups,base,base,fmt,horizon,eligible,{},w)
                priority=[(y+w+i)%n for i in range(n)]
                cache={}
                if w<5:
                    if enabled:
                        for seat in range(n):transact(warm[seat],ctx,base_ctx,scores,"recent_value",seat,priority,True,cache)
                else:
                    for seat in range(n):
                        chosen={}
                        for arm in ARMS:
                            state=states[(seat,arm)]
                            logs=transact(state,ctx,base_ctx,scores,arm,seat,priority,enabled,cache)
                            for lg in logs:
                                x=dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,enabled=enabled,**lg);claimlog.append(x)
                                if lg["focal"] and lg["add"]:focalmoves.append(x)
                            own=state["teams"][seat];line=selected(own,groups,base,fmt,team,w,game)
                            chosen[arm]=line;by_starter[(seat,arm,w)]=set(line)
                            rosterlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,roster="|".join(own),starters="|".join(line),empty=len(l.slots(fmt))-len(line)))
                        # No outcomes before all compared policies have chosen.
                        for tier in ("recorded","inferred_bye"):
                            points={p:v for p in {i for q in chosen.values() for i in q} if np.isfinite(v:=actual(w,p,tier))}
                            for aa,bb in COMPS:
                                pairlog.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,tier=tier,arm=aa,reference=bb,
                                    delta=s.paired_delta(chosen[aa],chosen[bb],points),changed=set(chosen[aa])!=set(chosen[bb])))
                # After all claims and lineups, admit current scoring observations.
                for p,(pos,score) in weekly.get(w,{}).items():
                    if p not in groups:groups[p]=pos
                    if groups[p]==pos:
                        history[p].append((w,score));usage[p].append((w,*rawkey[(w,p)]))
                        t=rawteam.get((w,p))
                        if t:teamhist[p].append((w,t))
            for m in focalmoves:
                p=m["add"];d=m["drop"];w=m["week"];seat=m["seat"]-1;arm=m["policy"]
                vals=[outpts.get((j,p),np.nan) for j in range(w,w+3)]
                drops=[outpts.get((j,d),np.nan) for j in range(w,w+3)]
                starts=[p in by_starter.get((seat,arm,j),set()) for j in range(w,w+3)]
                skill=rawpos.get(p) in f.POS;hits=sum(np.isfinite(v) and v>=f.START[rawpos[p]] for v in vals) if skill else 0
                unknown=sum(not np.isfinite(v) for v in vals)
                pickups.append(dict(season=y,format=fmt_name,seat=seat+1,week=w,policy=arm,add=p,drop=d,bonus=m["bonus"],
                  skill=skill,documented=bool(skill and hits>=2),unresolved=bool(skill and hits<2 and hits+unknown>=2),
                  started_weeks=sum(starts),known_started_points=sum(v for v,st in zip(vals,starts) if st and np.isfinite(v)),
                  unknown_starts=sum(st and not np.isfinite(v) for v,st in zip(vals,starts)),
                  add0=vals[0],add1=vals[1],add2=vals[2],drop0=drops[0],drop1=drops[1],drop2=drops[2]))
            print("FORMAT_COMPLETE",y,fmt_name,len(focalmoves),flush=True)
    pairs=pd.DataFrame(pairlog);claims=pd.DataFrame(claimlog);rosters=pd.DataFrame(rosterlog);picks=pd.DataFrame(pickups)
    assert draft_checks==100 and len(rosters)==4000 and len(pairs)==10000
    metrics,common,diagnostics,follow=summarize(pairs,claims,rosters,picks)
    for q,n in [(pairs,"paired"),(claims,"claims"),(rosters,"focal_rosters"),(picks,"pickup_followups")]:
        q.to_csv(out/f"{n}.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    j=f.cleanjson(dict(experiment="FI-EDGE-003",status="EXPLORATORY_COMPETITIVE_SYNTHETIC",source_score_sha=score_sha,rules=RULES,
       years=list(YEARS),draft_scenarios=draft_checks,roster_weeks=len(rosters),paired_rows=len(pairs),claims_rows=len(claims),
       pickup_rows=len(picks),skips=skips,metrics=metrics,common=common,claims=diagnostics,pickups=follow,
       file_sha={p.name:f.sha(p) for p in out.glob("*.csv.gz")},tests_pass=True,
       limitations=["5 reused historical seasons; 2025 chronological replication not pristine holdout; scenarios share outcomes, not independent.",
       "Synthetic persistent ownership, seeded ADP dispersion, two formats; no real ownership or FAAB; predetermined rotating priority; up to three frozen claims, one move per manager/week, no same-round reclaims.",
       "No injury/news/current roster data; prior stats with last known team bye proxy; common points-based lineup at first kickoff, empty slots zero. Paired shared starter cancels missing scores; differing unresolved left unknown. Inferred bye sensitivity only.",
       "Top one per source-position free candidate with >=15% score can receive .75 priority bonus after common hurdle; shared top-three union shortlist with baseline and opportunity, no automatic acquisition; operator-defined rules. No profit/ESPN/title claims."]))
    (out/"summary.json").write_text(json.dumps(j,indent=2,allow_nan=False)+"\n")
    for q in common:
        if q["tier"]=="recorded" and q["scope"]!="all":print("COMMON",q,flush=True)
    print("DONE",len(rosters),len(pairs),len(claims),len(picks),flush=True)
if __name__=="__main__":main()
