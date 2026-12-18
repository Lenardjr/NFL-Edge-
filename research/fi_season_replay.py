"""FI-SEASON-001: persistent synthetic leagues, historical weekly PPR replay.
No target-season outcomes used before their weekly close. Development only.
"""
import hashlib
import json
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import fi_draft_decisions as d
import fi_draft_adaptive as adaptive
import fi_draft_expanded as exp
from fi_draft_baseline import clean

OUT=Path("fi_season_replay")
WEEKS=14
ARMS={
    "adp_static":("adp",False,False),
    "adp_weekly":("adp",True,False),
    "adaptive_weekly":("adaptive",True,False),
    "adp_waiver":("adp",True,True),
    "adaptive_waiver":("adaptive",True,True),
}
COMPARISONS=[
    ("adp_weekly","adp_static"),("adaptive_weekly","adp_weekly"),
    ("adp_waiver","adp_weekly"),("adaptive_waiver","adaptive_weekly"),
    ("adaptive_waiver","adp_static"),("adaptive_waiver","adp_waiver"),
]
def full_draft(board,fmt,focal,noise,policy,repl):
    """Same draft rules as FI-DRAFT-005/006, preserving all owners."""
    n=fmt["teams"]; req=d.required(fmt)
    rounds=int(req.sum()+fmt["flex"]+fmt["bench"])
    order=[s for r in range(rounds) for s in (range(n) if r%2==0 else range(n-1,-1,-1))]
    counts=np.zeros((n,len(req)),int)
    stock=np.bincount(board.group,minlength=len(req))
    available=np.ones(len(board.adp),bool)
    opp=np.argsort(noise,kind="stable")
    rosters=[[] for _ in range(n)]
    turns=np.flatnonzero(np.array(order)==focal)
    picks=[]
    for k,owner in enumerate(order):
        remaining=rounds-len(rosters[owner])-1
        def legal(i):
            return available[i] and d.legal(i,owner,counts,remaining,stock,req,fmt["flex"],board.group)
        if owner==focal:
            cand=[]
            for i in np.flatnonzero(available):
                if legal(i):cand.append(int(i))
                if len(cand)>=2*n:break
            nxt=turns[turns>k];gap=int(nxt[0]-k-1) if len(nxt) else 0
            i=adaptive.choose(policy,board,rosters[owner],cand,available,req,fmt,repl,gap)
            picks.append((k+1,i))
        else:
            i=next((int(i) for i in opp if legal(i)),None)
        if i is None:raise ValueError("Illegal draft")
        available[i]=False;counts[owner,board.group[i]]+=1;stock[board.group[i]]-=1
        rosters[owner].append(i)
    assert len({i for r in rosters for i in r})==n*rounds
    assert all(d.deficit(c,req,fmt["flex"])==0 for c in counts)
    return rosters,picks

def signature(r,groups,fmt):
    c=Counter(groups[i] for i in r)
    req=fmt["required"]
    return all(c[p]>=n for p,n in req.items()) and sum(c[p]-n for p,n in req.items() if p!="QB")>=fmt["flex"] and c["QB"]<=2

def lineup(roster,groups,values,fmt):
    selected=[]; extras=[]
    for p,n in fmt["required"].items():
        ranked=sorted((i for i in roster if groups[i]==p),key=lambda i:(-values[i],i))
        assert len(ranked)>=n
        selected+=ranked[:n]
        if p!="QB":extras+=ranked[n:]
    selected+=sorted(extras,key=lambda i:(-values[i],i))[:fmt["flex"]]
    assert len(set(selected))==sum(fmt["required"].values())+fmt["flex"]
    return selected

def forecasts(prior,groups,history,w):
    # Schedule-independent: no injury, bye, or lineup availability claim.
    result={}
    for i,p in groups.items():
        h=history.get(i,[])
        last=[q for q in h if q[0]>=w-4]
        # Blend preseason estimate and trailing observed performance; prior
        # shrinkage 3 games. Missing records are not scored as zero.
        b=prior.get(i,0.)
        score=(3*b+sum(q[1] for q in last))/(3+len(last))
        if h and h[-1][0]<w-1:
            score*=.85**min(3,w-1-h[-1][0])
        result[i]=score
    return result

def utility(roster,groups,v,fmt):
    s=lineup(roster,groups,v,fmt)
    return sum(v[i] for i in s)+.25*sum(v[i] for i in roster if i not in s)

def waiver(roster,owned,groups,v,history,fmt,w):
    if w<3:return roster,None
    # Must have >=2 recorded earlier weeks, including last week. Free agents
    # appear only after first observation; no target-week player list.
    candidates=sorted((i for i in groups if i not in owned and len(history.get(i,[]))>=2
                     and history[i][-1][0]==w-1),key=lambda i:(-v[i],i))[:24]
    best=(2.,None,None)
    u=utility(roster,groups,v,fmt)
    for add in candidates:
        for drop in roster:
            q=[i for i in roster if i!=drop]+[add]
            if not signature(q,groups,fmt):continue
            gain=utility(q,groups,v,fmt)-u
            if gain>best[0]+1e-8:best=(gain,add,drop)
    if best[1] is None:return roster,None
    gain,add,drop=best
    return [i for i in roster if i!=drop]+[add],(add,drop,gain)

def paired_delta(a,b,outcomes):
    # Shared starter IDs cancel even if their actual points are unresolved.
    add=set(a)-set(b);drop=set(b)-set(a)
    if any(i not in outcomes for i in add|drop):return np.nan
    return sum(outcomes[i] for i in add)-sum(outcomes[i] for i in drop)

def play(initial,focal,prior,initial_groups,weekly,fmt,arm,weeks=WEEKS):
    _,dynamic,manage=ARMS[arm]
    rosters=[list(x) for x in initial]
    original=[list(x) for x in initial]
    groups=dict(initial_groups)
    history=defaultdict(list)
    static=lineup(rosters[focal],groups,prior,fmt)
    snapshots=[]
    for w in range(1,weeks+1):
        # Current-week records are read only AFTER roster and lineup decision.
        owned={i for r in rosters for i in r}
        v=forecasts(prior,groups,history,w) if dynamic else prior
        previous=list(rosters[focal])
        move=None
        if manage:
            rosters[focal],move=waiver(previous,owned,groups,v,history,fmt,w)
        if move:
            add,drop,gain=move
            assert add not in owned and drop in previous
            assert set(rosters[focal])==(set(previous)-{drop})|{add}
        else:assert rosters[focal]==previous
        assert all(rosters[t]==original[t] for t in range(len(rosters)) if t!=focal)
        flat=[i for r in rosters for i in r]
        assert len(flat)==len(set(flat)) and len(rosters[focal])==len(original[focal])
        assert signature(rosters[focal],groups,fmt)
        selected=lineup(rosters[focal],groups,v,fmt) if dynamic else static
        assert set(selected).issubset(rosters[focal])
        actual={i:val for i,(p,val) in weekly.get(w,{}).items()}
        missing=sum(i not in actual for i in selected)
        snapshots.append(dict(week=w,starters=tuple(selected),roster=tuple(rosters[focal]),
                              move=move,missing=missing,actual=sum(actual[i] for i in selected) if not missing else np.nan))
        for i,(p,val) in weekly.get(w,{}).items():
            if i not in groups:groups[i]=p
            if groups[i]==p:history[i].append((w,val))
    return snapshots

def key_for(r):
    return str(r.pid) if pd.notna(r.pid) else "unmapped-adp:"+str(r.player_id)

def load_weeks(y):
    old=y>=2021; root=d.OLD if old else d.EXP/"raw_older"
    manifest=json.loads(((d.OLD if old else d.EXP)/"summary.json").read_text())
    name=f"weekly_{y}.csv";path=root/name
    receipt=manifest["receipts" if old else "new_receipts"][name]
    if hashlib.sha256(path.read_bytes()).hexdigest()!=receipt["sha256"]:raise ValueError("Weekly digest mismatch")
    z=exp.weekly_rows(pd.read_csv(path,low_memory=False),y)
    return z[z.position.isin(["QB","RB","WR","TE"]) & z.week.le(WEEKS)]

def weekly_records(raw,fmt):
    result=defaultdict(dict)
    for r in raw.itertuples():
        p="REC" if "REC" in fmt["required"] and r.position in ("WR","TE") else r.position
        result[int(r.week)][str(r.player_id)]=(p,float(r.fantasy_points_ppr))
    return result

def self_test():
    fmt={"teams":2,"required":{"QB":1,"RB":1,"REC":1},"flex":1,"bench":1}
    prior={"q":10,"r":9,"a":8,"b":7,"c":3,"q2":10,"r2":9,"a2":8,"b2":7,"c2":3}
    groups={i:("QB" if i.startswith("q") else "RB" if i.startswith("r") else "REC") for i in prior}
    initial=[["q","r","a","b","c"],["q2","r2","a2","b2","c2"]]
    weekly={w:{i:(p,prior[i]) for i,p in groups.items()}|{"new":("REC",35.)} for w in range(1,5)}
    a=play(initial,0,prior,groups,weekly,fmt,"adaptive_waiver",4)
    assert a[0]["move"] is None and a[1]["move"] is None
    assert a[2]["move"][0]=="new" and "new" in a[3]["roster"]
    modified=dict(weekly);modified[3]={"new":("REC",-1000.)};modified[4]={}
    b=play(initial,0,prior,groups,modified,fmt,"adaptive_waiver",4)
    for x,y in zip(a[:3],b[:3]):
        assert (x["roster"],x["starters"],x["move"])==(y["roster"],y["starters"],y["move"])
    assert paired_delta(["a","b"],["a","c"],{"b":5,"c":2})==3
    assert np.isnan(paired_delta(["a","b"],["a","c"],{"b":5}))
    assert paired_delta(["a"],["a"],{})==0
    print("PERSISTENCE_INVARIANCE_TESTS_PASS",flush=True)

def run(z):
    trials=[];pairs=[];roster_log=[];draft_checks=0
    for y,g in z.groupby("season"):
        raw=load_weeks(int(y))
        for fmt_name,fmt in d.FORMATS.items():
            board,rows,_=d.make_board(g,fmt)
            keys=[key_for(r) for r in rows.itertuples()]
            if len(set(keys))!=len(keys):raise ValueError("Duplicate canonical identity")
            groups={k:board.positions[board.group[i]] for i,k in enumerate(keys)}
            # Older-epoch board values normalized to 17 games by original model.
            prior={k:float(board.projections["blend"][i])/17 for i,k in enumerate(keys)}
            weekly=weekly_records(raw,fmt)
            repl={m:d.replacement(board,fmt,m) for m in d.FIELDS}
            n=fmt["teams"]
            for seat in range(n):
                # Fresh fixed noise panel, one run per seat; reused seasons.
                rng=np.random.default_rng(np.random.SeedSequence([20261218,int(y),n,seat]))
                noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                drafts={}
                for method,policy in [("adp","adp"),("adaptive","market_value" if n==8 else "starter_scarcity")]:
                    r,p=full_draft(board,fmt,seat,noise,policy,repl)
                    if policy in ("adp","market_value"):
                        rr,pp=d.draft(board,fmt,seat,noise,policy,repl)
                        assert r[seat]==rr and p==pp
                        draft_checks+=1
                    drafts[method]=[[keys[i] for i in team] for team in r]
                scenario=dict(season=int(y),format=fmt_name,seat=seat+1)
                histories={}
                for arm,(method,_,_) in ARMS.items():
                    h=play(drafts[method],seat,prior,groups,weekly,fmt,arm)
                    histories[arm]=h
                    for x in h:
                        m=x["move"]
                        trials.append(dict(**scenario,arm=arm,week=x["week"],actual=x["actual"],missing=x["missing"],move=int(m is not None)))
                        roster_log.append(dict(**scenario,arm=arm,week=x["week"],starters="|".join(x["starters"]),
                            roster="|".join(x["roster"]),add=m[0] if m else "",drop=m[1] if m else "",gain=m[2] if m else None))
                for arm,ref in COMPARISONS:
                    for a,b in zip(histories[arm],histories[ref]):
                        actual={k:v for k,(_,v) in weekly.get(a["week"],{}).items()}
                        pairs.append(dict(**scenario,arm=arm,reference=ref,week=a["week"],
                            delta=paired_delta(a["starters"],b["starters"],actual),
                            changed=set(a["starters"])!=set(b["starters"])))
            print("SEASON_REPLAY_COMPLETE",y,fmt_name,flush=True)
    return pd.DataFrame(trials),pd.DataFrame(pairs),pd.DataFrame(roster_log),draft_checks

def summarize(t,p):
    results=[]
    for (fmt,arm,ref),g in p.groupby(["format","arm","reference"]):
        known=g[g.delta.notna()]
        changed=g[g.changed]
        kchanged=changed[changed.delta.notna()]
        seasons=g.groupby(["season","seat"]).delta.agg(["count","sum"])
        complete=seasons[seasons["count"].eq(WEEKS)]
        years=known.groupby("season").delta.mean()
        results.append(dict(format=fmt,arm=arm,reference=ref,attempts=len(g),resolved=len(known),
            resolved_changed=len(kchanged),changed=len(changed),mean_delta=float(known.delta.mean()),
            mean_changed_delta=float(kchanged.delta.mean()),higher_rate=float(known.delta.gt(1e-8).mean()),
            lower_rate=float(known.delta.lt(-1e-8).mean()),positive_years=int(years.gt(0).sum()),
            by_year=years.to_dict(),complete_scenarios=len(complete),attempted_scenarios=len(seasons),
            complete_mean_delta=float(complete["sum"].mean())))
    # Same scenario/week fully resolved across all arms for fair comparison.
    wide=p.pivot(index=["season","format","seat","week"],columns=["arm","reference"],values="delta")
    common=wide.dropna()
    common_result=[]
    for fmt in d.FORMATS:
        h=common[common.index.get_level_values("format")==fmt]
        common_result.append(dict(format=fmt,n=len(h),mean_delta=[dict(arm=a,reference=b,mean=float(h[(a,b)].mean())) for a,b in COMPARISONS]))
    coverage=t.groupby(["format","arm"]).agg(attempts=("week","size"),full_actual=("actual","count"),moves=("move","sum"),missing_starters=("missing","sum")).reset_index().to_dict("records")
    return results,common_result,coverage

def main():
    self_test()
    OUT.mkdir(exist_ok=True)
    z=d.verified_inputs()
    t,p,l,checks=run(z)
    results,common,coverage=summarize(t,p)
    t.to_csv(OUT/"weeks.csv",index=False);p.to_csv(OUT/"paired.csv",index=False);l.to_csv(OUT/"rosters.csv",index=False)
    s=clean(dict(experiment="FI-SEASON-001",status="EXPLORATORY_REUSED_SEASONS",weeks=WEEKS,
        seasons=list(range(2018,2026)),scenarios=len(t)//(WEEKS*len(ARMS)),draft_replication_checks=checks,
        invariance_test=True,weekly_policy="three-game prior shrinkage; last four calendar weeks observed; no pregame availability; one focal waiver after two recorded games, more than two projected utility points",
        arms=ARMS,comparisons=results,common_weeks=common,coverage=coverage,
        limits=["Synthetic rooms and ADP source from 12-team mock drafts; shallow benches; no K/DST.",
                "Weeks 1–14 only; no playoffs or championship claims; no opponent waivers/trades.",
                "Earlier weeks only, but archived stats and mapping are retrospective, not point-in-time feeds.",
                "No pregame injury/bye inputs; unknown outcomes not zeros; pairwise missing contrasts unresolved.",
                "Simple exploratory weekly and waiver rules, not the exact prior acquisition/lineup models.",
                "Reuse of historical seasons; no independent production or ESPN validation."]))
    (OUT/"summary.json").write_text(json.dumps(s,indent=2,allow_nan=False)+"\n")
    print(json.dumps(s,allow_nan=False),flush=True)

if __name__=="__main__":main()
