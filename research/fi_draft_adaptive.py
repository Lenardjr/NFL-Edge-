"""FI-DRAFT-006: fixed adaptive draft policies, exploratory historical replay.

Policies were specified after inspecting FI-DRAFT-005's full sample, so even
the new random board sample is not an independent season-level validation.
"""
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import fi_draft_decisions as d
from fi_draft_baseline import clean

OUT = Path("fi_draft_adaptive")
OLD = Path("fi_draft_decisions")
POLICIES = ("adp", "market_value", "early_scarcity", "format_hybrid", "starter_scarcity")
BOARDS = {"replay": (20261216, 4), "new_noise": (20261217, 2)}
KEY = ["panel", "season", "format", "seat", "rep"]
BASE_CHOOSE = d.choose_focal


def route(policy, roster, board, req, fmt):
    rnd = len(roster) + 1
    if policy == "early_scarcity":
        return "market_value" if rnd <= 3 else "adp"
    if policy == "format_hybrid":
        return "market_value" if rnd <= 3 or (fmt["teams"] == 8 and rnd >= 7) else "adp"
    if policy == "starter_scarcity":
        counts = np.bincount(board.group[roster], minlength=len(req))
        return "market_value" if d.deficit(counts, req, fmt["flex"]) > 0 else "adp"
    return policy


def choose(policy, board, roster, candidates, available, req, fmt, repl, gap):
    return BASE_CHOOSE(route(policy, roster, board, req, fmt), board, roster, candidates, available, req, fmt, repl, gap)


def simulated(z):
    scores, picks = [], []
    with patch.object(d, "choose_focal", choose):
        for year, g in z.groupby("season"):
            for fmt_name, fmt in d.FORMATS.items():
                board, rows, _ = d.make_board(g, fmt)
                n = fmt["teams"]
                repl = {m:d.replacement(board, fmt, m) for m in d.FIELDS}
                req = d.required(fmt)
                actual = rows.actual.to_numpy(float)
                for panel, (seed, reps) in BOARDS.items():
                    for seat in range(n):
                        for rep in range(reps):
                            rng = np.random.default_rng(np.random.SeedSequence([seed,int(year),n,seat,rep]))
                            noise = np.maximum(.5, board.adp + rng.normal(size=len(board.adp))*board.std)
                            for policy in POLICIES:
                                roster, chosen = d.draft(board,fmt,seat,noise,policy,repl)
                                lineup = d.starters(roster,board,fmt)
                                known = np.isfinite(actual[lineup])
                                row = dict(zip(KEY, (panel,int(year),fmt_name,seat+1,rep)))
                                row["strategy"] = policy
                                scores.append(dict(**row,
                                    expected=float(board.projections["blend"][lineup].sum()),
                                    actual=float(actual[lineup].sum()) if known.all() else np.nan,
                                    unresolved_starters=int((~known).sum()),
                                    starter_ids="|".join(str(board.ids[i]) for i in lineup)))
                                for rnd,(overall,i) in enumerate(chosen,1):
                                    picks.append(dict(**row,round=rnd,skill_pick=overall,
                                        player_id=int(board.ids[i]),rule=route(policy,roster[:rnd-1],board,req,fmt),
                                        position=rows.position.iloc[i],name=rows.name.iloc[i],
                                        adp=float(board.adp[i]),starter=i in lineup))
                print("ADAPTIVE_COMPLETE",int(year),fmt_name,flush=True)
    return pd.DataFrame(scores),pd.DataFrame(picks)


def verify_replay(scores,picks):
    archived=json.loads(Path("data/fi_draft_research/decisions-run-49861829163-1.json").read_text())
    if archived!=json.loads((OLD/"summary.json").read_text()):
        raise ValueError("Previous simulation manifest mismatch")
    key=KEY[1:]+["strategy"]
    a=pd.read_csv(OLD/"draft_lineups.csv",dtype={"starter_ids":str})
    b=scores[scores.panel.eq("replay")]
    for col,df in [("source",a),("replay",b)]:
        q=df[df.strategy.isin(POLICIES[:2])]
        if len(q)!=1280 or q.duplicated(key).any():raise ValueError(f"Missing baseline: {col}")
    x=a[a.strategy.isin(POLICIES[:2])].merge(b[b.strategy.isin(POLICIES[:2])],on=key,validate="one_to_one",suffixes=("_old","_new"))
    if len(x)!=1280 or not x.starter_ids_old.eq(x.starter_ids_new).all():raise ValueError("Starter identity replay failed")
    for col in ["actual","expected","unresolved_starters"]:
        if not np.allclose(x[col+"_old"],x[col+"_new"],equal_nan=True,atol=1e-8):raise ValueError("Numeric replay mismatch "+col)
    p=pd.read_csv(OLD/"draft_picks.csv")
    p=p[p.strategy.isin(POLICIES[:2])]
    q=picks[picks.panel.eq("replay") & picks.strategy.isin(POLICIES[:2])]
    k=key+["round"]
    j=p.merge(q,on=k,validate="one_to_one",suffixes=("_old","_new"))
    if len(j)!=len(p) or len(j)!=len(q) or not j.player_id_old.eq(j.player_id_new).all() or not j.skill_pick_old.eq(j.skill_pick_new).all():raise ValueError("Exact pick replay failed")
    return dict(lineups=len(x),picks=len(j))


def evaluate(scores,picks):
    wide=scores.pivot(index=KEY,columns="strategy",values="actual")
    if set(wide)!=set(POLICIES) or len(wide)!=960:raise ValueError("Missing scenario")
    results=[]
    counts=[]
    for panel in [*BOARDS,"all"]:
        for fmt in d.FORMATS:
            h=wide[wide.index.get_level_values("format")==fmt]
            if panel!="all":h=h[h.index.get_level_values("panel")==panel]
            common=h.dropna()
            counts.append(dict(panel=panel,format=fmt,attempts=len(h),resolved_all=len(common),
                               resolved_by_strategy={k:int(h[k].notna().sum()) for k in POLICIES}))
            for sample in ["common","pairwise"]:
                for baseline in ["adp","market_value"]:
                    for st in POLICIES:
                        if st==baseline:continue
                        q=common if sample=="common" else h[[st,baseline]].dropna()
                        edge=q[st]-q[baseline]
                        yearly=edge.groupby(level="season").mean()
                        results.append(dict(panel=panel,format=fmt,sample=sample,reference=baseline,strategy=st,
                            n=len(edge),mean_edge=float(edge.mean()),median_edge=float(edge.median()),
                            higher_score_rate=float(edge.gt(1e-8).mean()),tie_rate=float(edge.abs().le(1e-8).mean()),
                            equal_year_mean=float(yearly.mean()),positive_years=int(yearly.gt(0).sum()),years=len(yearly),
                            by_year={str(y):float(v) for y,v in yearly.items()}))
    # Verify the 12-team adaptive band rule is exactly the early-only rule.
    check=picks[(picks.format=="12_standard") & picks.strategy.isin(("early_scarcity","format_hybrid"))]
    j=check.pivot(index=KEY+["round"],columns="strategy",values="player_id")
    if not j.early_scarcity.eq(j.format_hybrid).all():raise ValueError("Duplicate policy control failed")
    usage=picks.groupby(["panel","format","strategy","rule"]).size().reset_index(name="picks").to_dict("records")
    return results,counts,usage


def self_test():
    fmt={"teams":2,"required":{"QB":1,"RB":1,"REC":1},"flex":1,"bench":1}
    z=pd.DataFrame(dict(player_id=range(18),position=["QB","RB","WR"]*6,adp=range(1,19),draft_std=[1.]*18,
        market=np.linspace(200,100,18),blend=np.linspace(180,90,18),ridge_history=np.linspace(180,90,18),actual=np.arange(18.)))
    a,_,_=d.make_board(z,fmt)
    b,_,_=d.make_board(z.assign(actual=9999.),fmt)
    assert not hasattr(a,"actual")
    ra={m:d.replacement(a,fmt,m) for m in d.FIELDS}
    rb={m:d.replacement(b,fmt,m) for m in d.FIELDS}
    req=d.required(fmt)
    assert route("early_scarcity",[],a,req,fmt)=="market_value"
    assert route("early_scarcity",[0,1,2],a,req,fmt)=="adp"
    assert route("starter_scarcity",[0,1,2],a,req,fmt)=="market_value"
    assert route("starter_scarcity",[0,1,2,4],a,req,fmt)=="adp"
    assert route("format_hybrid",[0]*6,a,req,{"teams":8,"flex":1})=="market_value"
    assert route("format_hybrid",[0]*6,a,req,{"teams":12,"flex":1})=="adp"
    with patch.object(d,"choose_focal",choose):
        for p in POLICIES:
            r1,p1=d.draft(a,fmt,0,a.adp,p,ra)
            r2,p2=d.draft(b,fmt,0,b.adp,p,rb)
            assert r1==r2 and p1==p2 and len(d.starters(r1,a,fmt))==4
    print("ADAPTIVE_POLICY_TESTS_PASS",flush=True)


def main():
    self_test()
    OUT.mkdir(exist_ok=True)
    z=d.verified_inputs()
    scores,picks=simulated(z)
    replay=verify_replay(scores,picks)
    results,counts,usage=evaluate(scores,picks)
    s=clean(dict(experiment="FI-DRAFT-006",status="EXPLORATORY_REUSED_SEASONS",
        source_decision_run=49861829163,source_role_run=49859236730,
        policies=list(POLICIES),board_panels=BOARDS,scenarios=len(scores)//len(POLICIES),
        drafts=len(scores),exact_replay=replay,outcome_invariance=True,
        coverage=counts,comparisons=results,policy_usage=usage,
        limitations=["All 2018–25 seasons already informed previous research; the round rule was designed after viewing them.",
                     "New-noise panel tests scenario sensitivity, not unseen player outcomes.",
                     "Eight-team and twelve-team formats use same 12-team PPR ADP source; assumed rosters and static preseason-selected starters.",
                     "Missing outcomes never treated as zero; complete-case composition can bias results.",
                     "No weekly management, injury replacements, or head-to-head league results; no promotion from this backtest."]))
    scores.to_csv(OUT/"lineups.csv",index=False)
    picks.to_csv(OUT/"picks.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(s,indent=2,allow_nan=False))
    print("ADAPTIVE_RESULTS",json.dumps([r for r in s["comparisons"] if r["panel"]=="all" and r["sample"]=="common"]),flush=True)


if __name__=="__main__":
    main()
