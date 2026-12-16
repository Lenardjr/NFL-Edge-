"""FI-ACQ-001: one-move, roster-aware skill-position acquisition research.

Synthetic rooms; league availability reconstructed from prior scores, never
claimed as actual historical league ownership. All inputs to choices are
strictly prior completed-week player stats, frozen schedule week labels and
explicit simulated roster/availability sets. Outcomes attach afterward.
"""
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
import json
import numpy as np
import pandas as pd
import fi_waiver_breakouts as w

OUT=Path("fi_acquisition")
FORMATS={"8_combined":{"teams":8,"required":{"RB":2,"REC":2},"flex":1,"bench":3},
         "12_standard":{"teams":12,"required":{"RB":2,"WR":2,"TE":1},"flex":1,"bench":3}}
METHODS=("hold","recent","opportunity","roster_value")
SEED=20261216
# Exploratory fixed choices, not fitted on the evaluation outcomes.
DEPTH_WEIGHT=.20
MIN_GAIN=1.0 # projected 3-week roster utility points

@dataclass
class Board:
    ids:tuple
    names:tuple
    groups:tuple
    positions:tuple
    recent:np.ndarray
    prior:np.ndarray
    opp:np.ndarray
    proj:np.ndarray
    active:np.ndarray # 3 x n; current team scheduled in target calendar week


def histories(p,week):
    h=p[p.week.between(week-4,week-1)].copy()
    if h.empty:return pd.DataFrame()
    h["opp"]=.65*h.carries+1.5*h.targets
    recent=h[h.week.ge(week-2)]
    r=recent.groupby("player_id").agg(recent_rows=("week","size"),recent=("fantasy_points_ppr","sum"),opp=("opp","sum"))
    a=h.groupby("player_id").agg(prior_rows=("week","size"),prior=("fantasy_points_ppr","sum"))
    last=h.sort_values(["player_id","week"]).groupby("player_id").tail(1).set_index("player_id")
    z=last[["position","name","team"]].join(a).join(r)
    z=z[z.prior_rows.ge(2)&z.recent_rows.ge(1)].copy()
    z["recent"]/=2;z["opp"]/=2;z["prior"]/=4
    z["projection"]=(.50*z.recent+.25*z.prior+.25*z.opp).clip(lower=0.)
    return z.reset_index().sort_values("player_id").reset_index(drop=True)


def board(z,s,week,fmt):
    req=fmt["required"]
    g=z.position.replace({"WR":"REC","TE":"REC"}) if "REC" in req else z.position
    active=[]
    alias={"JAC":"JAX","WSH":"WAS","LAR":"LA","OAK":"LV","SD":"LAC","STL":"LA"}
    for j in range(week,week+3):
        a=s[s.week.eq(j)]
        teams={alias.get(t,t) for t in set(a.home_team)|set(a.away_team)}
        active.append(z.team.map(lambda t:alias.get(t,t) in teams).to_numpy(bool))
    return Board(tuple(z.player_id),tuple(z.name),tuple(g),tuple(z.position),z.recent.to_numpy(float),z.prior.to_numpy(float),
                 z.opp.to_numpy(float),z.projection.to_numpy(float),np.array(active,dtype=bool))


def league_rooms(b,fmt,rng):
    # Synthetic league-wide roster assignment from prior scoring only.
    # Market board: four-week recorded PPR + fixed Gaussian noise in PPR units.
    # Fixed mandatory positional rounds, one flex round, three bench rounds.
    teams=fmt["teams"]
    noise=b.prior+rng.normal(0,3,size=len(b.ids))
    order=list(np.argsort(-noise,kind="stable"))
    rosters=[[] for _ in range(teams)]
    unused=set(order)
    slots=[g for g,n in fmt["required"].items() for _ in range(n)]+["ANY"]*(fmt["flex"]+fmt["bench"])
    for rnd,slot in enumerate(slots):
        seats=range(teams) if rnd%2==0 else range(teams-1,-1,-1)
        for seat in seats:
            i=next((i for i in order if i in unused and (slot=="ANY" or b.groups[i]==slot)),None)
            if i is None:raise ValueError("Insufficient synthetic draft pool")
            rosters[seat].append(int(i));unused.remove(i)
    all_owned=[i for r in rosters for i in r]
    if len(all_owned)!=len(set(all_owned)) or any(not legal(r,b,fmt) for r in rosters):
        raise ValueError("Invalid synthetic room")
    return rosters,unused


def legal(r,b,fmt):
    req=fmt["required"]
    return (len(r)==len(set(r)) and len(r)==sum(req.values())+fmt["flex"]+fmt["bench"] and
            all(sum(b.groups[i]==g for i in r)>=n for g,n in req.items()))


def lineup(r,b,fmt,j,absent=None):
    # Slot-constrained optimal projected lineup; no future actuals.
    eligible=[i for i in r if i!=absent and b.active[j,i]]
    order=sorted(eligible,key=lambda i:(-b.proj[i],i))
    chosen=[]
    for g,n in fmt["required"].items():
        chosen.extend([i for i in order if b.groups[i]==g][:n])
    used=set(chosen)
    chosen.extend([i for i in order if i not in used][:fmt["flex"]])
    return tuple(chosen)


def projection(line,b):
    return float(sum(b.proj[i] for i in line))


def roster_utility(r,b,fmt):
    normal=0.;stress=0.
    for j in range(3):
        l=lineup(r,b,fmt,j)
        v=projection(l,b)
        normal+=v
        # Mean of removing each planned starter, illustrative depth stress
        # not a calibrated injury probability.
        stress+=float(np.mean([projection(lineup(r,b,fmt,j,i),b) for i in l])) if l else 0.
    return normal,stress,(1-DEPTH_WEIGHT)*normal+DEPTH_WEIGHT*stress


def moves(b,fmt,own,available,protected=()):
    own=tuple(own);available=set(available)
    if not legal(own,b,fmt) or set(own)&available or any(i<0 or i>=len(b.ids) for i in available|set(own)):
        raise ValueError("Illegal ownership input")
    protected=set(protected)
    if not protected.issubset(own):raise ValueError("Protected player not owned")
    planned={i for j in range(3) for i in lineup(own,b,fmt,j)}
    drop=[i for i in own if i not in planned|protected]
    # Same bounded shortlist for each policy: top four per skill position
    # on either recent points, opportunity, or projected points.
    short=set()
    for pos in w.POSITIONS:
        p=[i for i in available if b.positions[i]==pos]
        for score in (b.recent,b.opp,b.proj):
            short.update(sorted(p,key=lambda i:(-score[i],i))[:4])
    base=roster_utility(own,b,fmt)
    options=[]
    for add in sorted(short):
        for cut in sorted(drop):
            r=tuple(i for i in own if i!=cut)+(add,)
            if not legal(r,b,fmt):continue
            v=roster_utility(r,b,fmt)
            options.append(dict(add=add,drop=cut,roster=r,recent=float(b.recent[add]-b.recent[cut]),opp=float(b.opp[add]-b.opp[cut]),
                                normal=v[0]-base[0],depth=v[1]-base[1],value=v[2]-base[2]))
    hold=dict(add=None,drop=None,roster=own,recent=0.,opp=0.,normal=0.,depth=0.,value=0.)
    result={"hold":hold}
    for method,field,threshold in (("recent","recent",1e-9),("opportunity","opp",1e-9),("roster_value","value",MIN_GAIN)):
        # Tie break by smaller IDs, no hidden goal; no forced acquisition.
        best=max(options,key=lambda a:(a[field],-a["add"],-a["drop"]),default=hold)
        result[method]=best if best[field]>=threshold else hold
    return result,dict(shortlist=len(short),legal_moves=len(options),protected=len(planned|protected),droppable=len(drop))


def exact_delta(a,ref,actual):
    # Shared player-starts cancel even if actual is missing. If a differing
    # player-week record is missing, the edge is unresolved, not zero-imputed.
    edge=0.
    for j,(l,r) in enumerate(zip(a,ref)):
        add=set(l)-set(r);cut=set(r)-set(l)
        values=[actual[j,i] for i in add|cut]
        if not np.isfinite(values).all():return np.nan
        edge+=sum(actual[j,i] for i in add)-sum(actual[j,i] for i in cut)
    return float(edge)


def outcome_matrix(p,b,week):
    q=p[p.week.between(week,week+2)].pivot(index="player_id",columns="week",values="fantasy_points_ppr")
    return q.reindex(index=b.ids,columns=range(week,week+3)).to_numpy(float).T


def season_sim(p,s,year):
    rows=[];diags=[]
    for week in w.season_weeks(s,year):
        h=histories(p,week)
        sched=s[s.season.eq(year)&s.game_type.eq("REG")]
        for fn,fmt in FORMATS.items():
            b=board(h,sched,week,fmt)
            # Only once here to score already-chosen actions; never passed
            # to roster generator, projection, lineup, or decision functions.
            a=outcome_matrix(p,b,week)
            rng=np.random.default_rng(np.random.SeedSequence([SEED,year,week,fmt["teams"]]))
            rooms,available=league_rooms(b,fmt,rng)
            seats=sorted(rng.choice(fmt["teams"],size=4,replace=False).tolist())
            for seat in seats:
                own=rooms[seat]
                decisions,diag=moves(b,fmt,own,available)
                # Same ex-ante arbitrary one-starter absence each week in
                # every strategy. Draw from hold lineup; not actual injuries.
                absent=[]
                for j in range(3):
                    hline=lineup(own,b,fmt,j)
                    absent.append(int(rng.choice(hline)) if hline else None)
                plan={m:[lineup(d["roster"],b,fmt,j) for j in range(3)] for m,d in decisions.items()}
                shocked={m:[lineup(d["roster"],b,fmt,j,absent[j]) for j in range(3)] for m,d in decisions.items()}
                for m,d in decisions.items():
                    if d["add"] is not None and (d["add"] not in available or d["drop"] not in own or len(set(d["roster"]))!=len(own)):raise ValueError("Invalid decision")
                    key=dict(season=year,week=int(week),format=fn,seat=int(seat+1),strategy=m)
                    rows.append(dict(**key,moved=d["add"] is not None,add_id=b.ids[d["add"]] if d["add"] is not None else None,
                        add_name=b.names[d["add"]] if d["add"] is not None else None,drop_id=b.ids[d["drop"]] if d["drop"] is not None else None,
                        drop_name=b.names[d["drop"]] if d["drop"] is not None else None,projected_normal_gain=d["normal"],projected_depth_gain=d["depth"],
                        projected_utility_gain=d["value"],normal_vs_hold=exact_delta(plan[m],plan["hold"],a),
                        stress_vs_hold=exact_delta(shocked[m],shocked["hold"],a),
                        normal_vs_recent=exact_delta(plan[m],plan["recent"],a),stress_vs_recent=exact_delta(shocked[m],shocked["recent"],a),
                        normal_vs_opportunity=exact_delta(plan[m],plan["opportunity"],a),stress_vs_opportunity=exact_delta(shocked[m],shocked["opportunity"],a)))
                diags.append(dict(season=year,week=int(week),format=fn,seat=int(seat+1),pool=len(b.ids),available=len(available),**diag))
    return rows,diags


def score_summary(z):
    keys=["season","week","format","seat"]
    # Common complete cases per outcome mode across all strategy-to-hold
    # contrasts; additional pairwise direct comparisons retain all resolved.
    common={}
    for mode in ("normal","stress"):
        pivot=z.pivot(index=keys,columns="strategy",values=mode+"_vs_hold")
        common[mode]=set(pivot.dropna().index)
    out=[]
    for (fmt,st),g in z.groupby(["format","strategy"]):
        for field in ("normal_vs_hold","stress_vs_hold","normal_vs_recent","stress_vs_recent","normal_vs_opportunity","stress_vs_opportunity"):
            mode=field.split("_")[0]
            for sample in ("pairwise","common"):
                h=g if sample=="pairwise" else g[[tuple(r) in common[mode] for r in g[keys].itertuples(index=False,name=None)]]
                for span,q in [("all",h),("2023_25",h[h.season.ge(2023)]),("moved",h[h.moved])]:
                    d=q[q[field].notna()]
                    e=d[field]
                    yearly=d.groupby("season")[field].mean()
                    out.append(dict(format=fmt,strategy=st,contrast=field,sample=sample,span=span,attempts=len(q),resolved=len(e),
                        mean_edge=float(e.mean()),median_edge=float(e.median()),positive_rate=float(e.gt(1e-8).mean()),tie_rate=float(e.abs().le(1e-8).mean()),
                        equal_year_mean=float(yearly.mean()),positive_years=int(yearly.gt(1e-8).sum()),years=len(yearly)))
    return out,{m:len(v) for m,v in common.items()}


def self_test():
    # Deliberately constructed roster, BYE-induced starter and player
    # available only if the caller explicitly supplies him.
    fmt={"teams":2,"required":{"RB":1,"REC":1},"flex":1,"bench":2}
    b=Board(tuple("abcdefg"),tuple("abcdefg"),("RB","REC","RB","REC","RB","REC","RB"),("RB","WR","RB","TE","RB","WR","RB"),
            np.array([15,13,10,6,3,8,99.]),np.array([15,13,10,6,3,8,99.]),np.array([15,13,10,6,3,8,99.]),
            np.array([15,13,10,6,3,8,99.]),np.array([[1,1,1,1,1,1,1],[0,1,1,1,1,1,1],[1,1,1,1,1,1,1]],bool))
    assert lineup([0,1,2,3,4],b,fmt,1)==(2,1,3)
    r,d=moves(b,fmt,[0,1,2,3,4],{5})
    assert r["roster_value"]["add"]==5 and r["roster_value"]["drop"]==4
    assert r["roster_value"]["normal"]==2
    assert all(x["add"]!=6 for x in r.values())
    # An explicit protection can force hold.
    assert all(not v["add"] for v in moves(b,fmt,[0,1,2,3,4],{5},[4])[0].values())
    actual=np.full((3,7),np.nan);actual[0,5]=12;actual[0,4]=5
    assert exact_delta([(5,0),(),()],[(4,0),(),()],actual)==7
    assert exact_delta([(5,0),(),()],[(5,0),(),()],actual)==0
    assert np.isnan(exact_delta([(6,),(),()],[(4,),(),()],actual))
    p=pd.DataFrame([dict(player_id=f"p{i}",week=j,position="RB",name=f"P{i}",team="DET",carries=i,targets=2,fantasy_points_ppr=float(i+j)) for i in range(7) for j in range(1,8)])
    h=histories(p,5)
    poison=p.copy();poison.loc[poison.week.ge(5),["carries","targets","fantasy_points_ppr"]]=99999
    pd.testing.assert_frame_equal(h,histories(poison,5))
    pd.testing.assert_frame_equal(h,histories(p[p.week.lt(5)],5))
    print("ACQUISITION_LEGALITY_HOLD_DEPTH_AND_TEMPORAL_TESTS_PASS",flush=True)


def main():
    self_test();raw=OUT/"raw";raw.mkdir(parents=True,exist_ok=True)
    receipts={}
    def load(name,path):
        target=raw/name
        rec=w.download(target,path)
        # Don't persist signed redirect query strings.
        rec.pop("resolved_url",None);receipts[name]=rec
        return pd.read_csv(target,low_memory=False)
    s=load("schedule.csv","schedules/games.csv")
    decisions=[];diags=[]
    for y in w.YEARS:
        p=w.player_rows(load(f"player_{y}.csv",f"stats_player/stats_player_week_{y}.csv"),y)
        z,d=season_sim(p,s,y)
        decisions.extend(z);diags.extend(d)
        print("ACQUISITION_SEASON",y,len(d),flush=True)
    z=pd.DataFrame(decisions);diag=pd.DataFrame(diags)
    metrics,common=score_summary(z)
    usage=[]
    for (fmt,st),g in z.groupby(["format","strategy"]):
        usage.append(dict(format=fmt,strategy=st,scenarios=len(g),moves=int(g.moved.sum()),
            mean_projected_normal_gain=float(g.projected_normal_gain.mean()),mean_projected_depth_gain=float(g.projected_depth_gain.mean()),
            mean_projected_utility_gain=float(g.projected_utility_gain.mean())))
    def clean(v):
        if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
        if isinstance(v,list):return [clean(x) for x in v]
        if isinstance(v,(float,np.floating)) and not np.isfinite(v):return None
        return v
    out=clean(dict(experiment="FI-ACQ-001",status="SYNTHETIC_ACQUISITION_REPLAY",seasons=list(w.YEARS),
        formats=FORMATS,methods=list(METHODS),scenarios=len(diag),decisions=len(z),
        protected_starters=True,depth_weight=DEPTH_WEIGHT,min_utility_gain=MIN_GAIN,
        eligibility={"history":"2 of 4 prior records; >=1 of prior 2","shortlist":"top 4 per position for each of recent PPR, opportunity, blended projection, union","drop":"not projected starter any horizon week"},
        common_resolved=common,usage=usage,metrics=metrics,receipts=receipts,
        rooms=dict(mean_available=float(diag.available.mean()),mean_legal_moves=float(diag.legal_moves.mean()),no_legal_move=int(diag.legal_moves.eq(0).sum())),
        limitations=["Historical synthetic leagues rebuilt independently from prior four-calendar-week recorded PPR plus N(0,3) noise; not actual ownership or transactions.",
          "Assumed skill-only rosters: 8 team RB2/combined REC2/FLEX1/3 bench, 12 RB2/WR2/TE1/FLEX1/3 bench. QB/K/DST excluded; no FAAB, claims, IR or trade cost.",
          "Availability explicitly unrostered within simulated room; top four at each skill position by either recent PPR, opportunity or projected score shortlisted. No personal league supplied.",
          "Static forecasts 50% recent PPR, 25% prior-four PPR, 25% opportunity proxy; calendar missing history divided by window length, no verification of historical availability or injury. Known historical schedule week labels/last observed team determine projected byes.",
          "Projected starters protected across all three weeks; 80% planned lineup and 20% average single-starter absence stress utility with fixed +1 threshold, exploratory, not calibrated odds.",
          "Frozen lineup policy uses same projections after acquisition, no later weekly roster updates. Actual paired score edges cancel shared player-starts; differing missing scores unresolved. Shock removes same randomly selected projected hold starter across choices, not actual injuries.",
          "Repeated scenarios share outcomes; no independent win rates or actual league wins. Reused seasons; no prospective promotion."]))
    z.to_csv(OUT/"decisions.csv",index=False);diag.to_csv(OUT/"scenarios.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("ACQUISITION_RESULTS",json.dumps([m for m in out["metrics"] if m["span"]=="all" and m["sample"]=="common" and m["contrast"].endswith("hold")]),flush=True)

if __name__=="__main__":main()
