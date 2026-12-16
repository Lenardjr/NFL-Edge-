"""FI-DRAFT-005: paired synthetic snake drafts, 2018–25.

ADP mock-draft archives and point forecasts are historical, but simulated draft
rooms are not actual leagues. No outcomes in draft policy or starter selection.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import fi_draft_baseline as base

ROLE=Path("fi_draft_role")
OLD=Path("fi_draft_research")
EXP=Path("fi_draft_expanded")
OUT=Path("fi_draft_decisions")
STRATEGIES=("adp","market_value","blend_value","ridge_value","blend_wait")
REPS_PER_SEAT=4
FORMATS={
    "8_combined":{"teams":8,"required":{"QB":1,"RB":2,"REC":2},"flex":1,"bench":2},
    "12_standard":{"teams":12,"required":{"QB":1,"RB":2,"WR":2,"TE":1},"flex":1,"bench":2},
}
FIELDS=("market","blend","ridge_history")

@dataclass
class Board:
    adp:np.ndarray
    std:np.ndarray
    group:np.ndarray
    projections:dict
    positions:tuple
    ids:tuple

def verified_inputs():
    z=pd.read_csv(ROLE/"predictions.csv",low_memory=False)
    manifest=json.loads((ROLE/"summary.json").read_text())
    stored=json.loads(Path("data/fi_draft_research/role-run-49859236730-1.json").read_text())
    if manifest!=stored or not manifest["baseline_replicated"] or not manifest["outcome_invariance_passed"]:
        raise ValueError("Unexpected role archive")
    for name,receipt in manifest["receipts"].items():
        if hashlib.sha256((ROLE/name).read_bytes()).hexdigest()!=receipt["sha256"]:raise ValueError(f"Role receipt mismatch {name}")
    prior=json.loads((OLD/"summary.json").read_text())
    expanded=json.loads((EXP/"summary.json").read_text())
    if expanded!=json.loads(Path("data/fi_draft_research/expanded-run-49856068945-2.json").read_text()):raise ValueError("Expanded manifest mismatch")
    for y in range(2018,2026):
        path=(OLD if y>=2022 else EXP/"raw_older")/f"adp_{y}.json"
        receipt=(prior["receipts"] if y>=2022 else expanded["new_receipts"])[path.name]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=receipt["sha256"]:raise ValueError("ADP digest mismatch")
        raw=pd.DataFrame(json.loads(path.read_bytes())["players"])
        raw=raw[raw.position.isin(("QB","RB","WR","TE"))]
        q=z[z.season.eq(y)]
        if len(raw)!=len(q) or set(raw.player_id)!=set(q.player_id):raise ValueError("Draft board excludes or adds players")
        merged=q.merge(raw[["player_id","position","adp","stdev"]],on="player_id",validate="one_to_one",suffixes=("","_source"))
        if not merged.position.eq(merged.position_source).all() or not np.allclose(merged.adp,merged.adp_source):raise ValueError("ADP mismatch")
        z.loc[q.index,"draft_std"]=q.player_id.map(merged.set_index("player_id").stdev)
    if len(z[z.actual.notna()])!=1342 or not np.isfinite(z[list(FIELDS)].to_numpy(float)).all():raise ValueError("Unexpected forecasts")
    return z

def make_board(z,fmt):
    g=z.copy().sort_values(["adp","player_id"]).reset_index(drop=True)
    names=tuple(fmt["required"])
    pos=g.position.replace({"WR":"REC","TE":"REC"}) if "REC" in names else g.position
    idx=np.array([names.index(x) for x in pos],dtype=int)
    adp=g.adp.to_numpy(float)
    raw_std=pd.to_numeric(g.draft_std,errors="coerce").to_numpy(float)
    valid=np.isfinite(raw_std)&(raw_std>=0)
    # If provider dispersion unavailable use 10% price, minimum one pick.
    std=np.where(valid,raw_std,np.maximum(1,adp*.1))
    b=Board(adp,std,idx,{k:g[k].to_numpy(float) for k in FIELDS},names,tuple(g.player_id))
    return b,g,int((~valid).sum())

def required(fmt):
    return np.array(list(fmt["required"].values()),dtype=int)

def deficit(count,req,flex):
    missing=int(np.maximum(0,req-count).sum())
    surplus=int(np.maximum(0,count[1:]-req[1:]).sum())
    return missing+max(0,flex-surplus)

def legal(i,owner,counts,remaining,stock,req,flex,groups):
    p=groups[i]
    # Preserve enough inventory for every team's fixed starting slot deficits.
    before=max(0,int(req[p]-counts[owner,p]))
    after=max(0,int(req[p]-counts[owner,p]-1))
    aggregate=int(np.maximum(0,req[p]-counts[:,p]).sum())-before+after
    if stock[p]-1<aggregate:return False
    if p==0 and counts[owner,p]>=2:return False
    new=counts[owner].copy();new[p]+=1
    return deficit(new,req,flex)<=remaining

def replacement(board,fmt,field):
    n=fmt["teams"];req=required(fmt);values=board.projections[field]
    ranks=req*n
    if "REC" in board.positions:
        ranks[1]+=int(np.ceil(n/2));ranks[2]+=int(np.floor(n/2))
    else:
        ranks[1]+=int(np.ceil(n/2));ranks[2]+=int(np.floor(n/2))
    result=[]
    for p,rank in enumerate(ranks):
        q=np.sort(values[board.group==p])[::-1]
        if len(q)<=rank:raise ValueError("Not enough replacement data")
        result.append(float(q[rank]))
    return np.array(result)

def utility(roster,groups,values,req,flex,repl):
    # Project a lineup padded with replacement-level mandatory slots and
    # a virtual flex. Only real drafted players can spill into flex.
    extras=[];total=0.
    for p,num in enumerate(req):
        a=sorted((float(values[i]) for i in roster if groups[i]==p),reverse=True)
        take=min(num,sum(v>repl[p] for v in a))
        total+=sum(a[:take])+(num-take)*repl[p]
        if p:extras.extend(a[take:])
    extras.extend([max(repl[1:])]*flex)
    return total+sum(sorted(extras,reverse=True)[:flex])

def choose_focal(strategy,board,roster,candidates,available,req,fmt,replacements,until_next):
    if strategy=="adp":return candidates[0]
    field={"market_value":"market","blend_value":"blend","ridge_value":"ridge_history","blend_wait":"blend"}[strategy]
    values=board.projections[field];repl=replacements[field];groups=board.group;flex=fmt["flex"]
    start=utility(roster,groups,values,req,flex,repl)
    def marginal(i):return utility([*roster,int(i)],groups,values,req,flex,repl)-start
    future={}
    if strategy=="blend_wait" and until_next>0:
        # Mean-ADP depletion estimate only; never use the simulated opponents'
        # random board or target outcomes to look ahead.
        remain=np.flatnonzero(available)
        likely=remain[min(until_next,len(remain)):]
        for p in range(len(req)):
            q=likely[groups[likely]==p]
            if len(q):
                best=q[np.argmax(values[q])]
                future[p]=max(0.,marginal(best))
            else:future[p]=0.
    scores=[]
    for i in candidates:
        delta=marginal(i)
        p=groups[i]
        score=delta+.02*max(0.,values[i]-repl[p])
        if future:score+=.5*max(0.,delta-future[p])
        scores.append(score)
    return candidates[int(np.argmax(scores))]

def draft(board,fmt,focal,noise,strategy,replacements):
    n=fmt["teams"];req=required(fmt);rounds=int(req.sum()+fmt["flex"]+fmt["bench"])
    if len(board.adp)<n*rounds:raise ValueError("Player pool smaller than draft")
    opponents=np.argsort(noise,kind="stable")
    counts=np.zeros((n,len(req)),dtype=int)
    stock=np.bincount(board.group,minlength=len(req));available=np.ones(len(board.adp),bool)
    rosters=[[] for _ in range(n)];focal_picks=[]
    order=[seat for r in range(rounds) for seat in (range(n) if r%2==0 else range(n-1,-1,-1))]
    turns=np.flatnonzero(np.array(order)==focal)
    for k,owner in enumerate(order):
        remaining=rounds-len(rosters[owner])-1
        def permissible(i):return available[i] and legal(i,owner,counts,remaining,stock,req,fmt["flex"],board.group)
        if owner==focal:
            # Limit to 2 league rounds of legally eligible players by mean ADP.
            cand=[]
            for i in np.flatnonzero(available):
                if permissible(i):cand.append(int(i))
                if len(cand)>=2*n:break
            if not cand:raise ValueError("No legal focal pick")
            nxt=turns[turns>k];gap=int(nxt[0]-k-1) if len(nxt) else 0
            i=choose_focal(strategy,board,rosters[owner],cand,available,req,fmt,replacements,gap)
            focal_picks.append((k+1,i))
        else:
            i=next((int(i) for i in opponents if permissible(i)),None)
            if i is None:raise ValueError("No legal opponent pick")
        available[i]=False;counts[owner,board.group[i]]+=1;stock[board.group[i]]-=1
        rosters[owner].append(i)
    flat=[i for r in rosters for i in r]
    if len(flat)!=n*rounds or len(set(flat))!=len(flat) or any(deficit(c,req,fmt["flex"])!=0 for c in counts):
        raise ValueError("Illegal roster or duplicate picks")
    return rosters[focal],focal_picks

def starters(roster,board,fmt):
    # Same preseason 75/25 lineup selection policy for every draft strategy.
    req=required(fmt);chosen=[];extra=[];values=board.projections["blend"]
    for p,num in enumerate(req):
        q=sorted((i for i in roster if board.group[i]==p),key=lambda i:(-values[i],board.adp[i],i))
        if len(q)<num:raise ValueError("Illegal roster")
        chosen.extend(q[:num])
        if p:extra.extend(q[num:])
    chosen.extend(sorted(extra,key=lambda i:(-values[i],board.adp[i],i))[:fmt["flex"]])
    if len(chosen)!=sum(req)+fmt["flex"]:raise ValueError("Incomplete starters")
    return chosen

def run(z):
    scores=[];picks=[];coverage=[]
    for y,g in z.groupby("season"):
        for name,fmt in FORMATS.items():
            board,rows,missing_std=make_board(g,fmt)
            n=fmt["teams"];repls={m:replacement(board,fmt,m) for m in FIELDS}
            # Outcomes never enter Board.
            points=rows.actual.to_numpy(float)
            coverage.append(dict(season=int(y),format=name,pool=len(rows),recorded=int(np.isfinite(points).sum()),missing_dispersion=missing_std,
                                 replacement={p:float(repls["market"][j]) for j,p in enumerate(board.positions)}))
            for seat in range(n):
                for rep in range(REPS_PER_SEAT):
                    rng=np.random.default_rng(np.random.SeedSequence([20261216,int(y),n,seat,rep]))
                    noise=np.maximum(.5,board.adp+rng.normal(size=len(board.adp))*board.std)
                    for st in STRATEGIES:
                        roster,selected=draft(board,fmt,seat,noise,st,repls)
                        lineup=starters(roster,board,fmt)
                        known=np.isfinite(points[lineup])
                        scores.append(dict(season=int(y),format=name,seat=seat+1,rep=rep,strategy=st,
                            expected=float(board.projections["blend"][lineup].sum()),
                            actual=float(points[lineup].sum()) if known.all() else np.nan,
                            unresolved_starters=int((~known).sum()),starter_ids="|".join(str(board.ids[i]) for i in lineup)))
                        for rnd,(overall,i) in enumerate(selected,1):
                            picks.append(dict(season=int(y),format=name,seat=seat+1,rep=rep,strategy=st,round=rnd,
                                skill_pick=overall,player_id=int(board.ids[i]),position=rows.position.iloc[i],name=rows.name.iloc[i],
                                adp=float(board.adp[i]),projected=float(board.projections["blend"][i]),
                                actual=float(points[i]),realized_vor=float(points[i]-repls["market"][board.group[i]]),starter=i in lineup))
            print("DRAFT_SIM_COVERAGE",json.dumps(coverage[-1]),flush=True)
    return pd.DataFrame(scores),pd.DataFrame(picks),coverage

def compare(scores,picks):
    keys=["season","format","seat","rep"]
    base_scores=scores[scores.strategy.eq("adp")][keys+["actual"]].rename(columns={"actual":"reference"})
    joined=scores.merge(base_scores,on=keys,validate="many_to_one")
    out=[];round_out=[]
    for (fmt,st),g in joined.groupby(["format","strategy"]):
        if st=="adp":continue
        for span,h in [("all",g),("recent_2023_25",g[g.season.ge(2023)]),*[(str(y),q) for y,q in g.groupby("season")]]:
            valid=h.actual.notna()&h.reference.notna();diff=h.loc[valid,"actual"]-h.loc[valid,"reference"]
            out.append(dict(format=fmt,strategy=st,span=span,attempts=len(h),paired=int(valid.sum()),
                strategy_unresolved=int(h.actual.isna().sum()),reference_unresolved=int(h.reference.isna().sum()),
                mean_edge=float(diff.mean()),win_rate=float(diff.gt(1e-8).mean()),tie_rate=float(diff.abs().le(1e-8).mean()),
                mean_actual=float(h.loc[valid,"actual"].mean()),mean_reference=float(h.loc[valid,"reference"].mean())))
    k=keys+["round"]
    a=picks[picks.strategy.eq("adp")][k+["realized_vor","player_id"]].rename(columns={"realized_vor":"reference_vor","player_id":"reference_player"})
    b=picks.merge(a,on=k,validate="many_to_one");b["band"]=np.select([b["round"].le(3),b["round"].le(6)],["1-3","4-6"],default="7+")
    for (fmt,st,band),g in b.groupby(["format","strategy","band"]):
        if st=="adp":continue
        valid=g.realized_vor.notna()&g.reference_vor.notna()
        d=g.loc[valid,"realized_vor"]-g.loc[valid,"reference_vor"]
        changed=g.player_id.ne(g.reference_player)
        round_out.append(dict(format=fmt,strategy=st,round_band=band,attempts=len(g),paired=int(valid.sum()),
                              changed=int(changed.sum()),mean_vor_edge=float(d.mean()),positive=float(d.gt(1e-8).mean())))
    return out,round_out

def main():
    OUT.mkdir(exist_ok=True)
    z=verified_inputs()
    scores,picks,coverage=run(z)
    comparisons,rounds=compare(scores,picks)
    result=base.clean(dict(experiment="FI-DRAFT-005",status="SYNTHETIC_DRAFT_REPLAY",source_run=49859236730,
        seed=20261216,reps_per_seat=REPS_PER_SEAT,formats=FORMATS,strategies=list(STRATEGIES),
        total_focal_drafts=len(scores),paired_scenarios=int(len(scores)/len(STRATEGIES)),coverage=coverage,
        comparisons=comparisons,round_comparisons=rounds,
        limits=["2018–25 outcomes from reused research years; simulated draft choices, not actual mock rooms or fantasy wins.",
          "Both formats use archived 12-team PPR mock ADP and dispersion. 8-team market and exact user roster settings not verified.",
          "Skill-position-only snake (no kicker/DST); 2 bench slots each; availability approximated by one common perturbed ADP board.",
          "All teams constrained to fill fixed starters/flex, QB cap 2. Focal value policies limited to first 2 league rounds of legal ADP-ranked available players.",
          "Replacement rank fixed at mandatory league-wide demand plus half-flex RB and half-flex WR/REC, first player beyond demand.",
          "Roster utility padded with replacement-level virtual starters; next-pick estimate uses mean ADP, 0.5 urgency weight.",
          "Actual scores graded only after decisions; static season-total starting lineup chosen with common preseason blend, no weekly substitutions, waiver, injury replacement or H2H simulation.",
          "Paired primary only when both lineups have every outcome recorded. No missing stats zero-imputed. Simulations within a season share realized player outcomes and aren't independent.",
          "Round value uses common ex-ante market replacement marks; different positions and draft choices, not independent pick tests."]))
    scores.to_csv(OUT/"draft_lineups.csv",index=False)
    picks.to_csv(OUT/"draft_picks.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("DRAFT_DECISION_RESULTS",json.dumps([x for x in result["comparisons"] if x["span"]=="all"]),flush=True)

if __name__=="__main__":main()
