"""FI-WAIVER-002 — alert deduplication, lead time and preseason market audit.

Read exact prior research artifacts; never use outcomes to form alerts.
Preseason ADP >120 is a late-price proxy, not verified waiver availability.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_draft_decisions as draft
import fi_waiver_breakouts as prev

ROOT=Path("fi_waiver_research")
OUT=Path("fi_waiver_alert_audit")
METHODS=("recent_points","opportunity")
MODES=("original","first_only","cooldown","quiet_cooldown","late_cooldown")
KEY=["season","week","position","player_id"]
THRESHOLD=prev.STARTER


def verified():
    m=json.loads((ROOT/"summary.json").read_text())
    archived=json.loads(Path("data/fi_waiver_research/breakouts-run-49864045490-1.json").read_text())
    if m!=archived or m["experiment"]!="FI-WAIVER-001" or not m["outcome_invariance_passed"]:
        raise ValueError("Wrong waiver research manifest")
    z=pd.read_csv(ROOT/"candidate_rows.csv",low_memory=False)
    picks=pd.read_csv(ROOT/"ranked_picks.csv",low_memory=False)
    if len(z)!=m["candidate_rows"] or len(picks)!=m["selected_rows"] or z.duplicated(KEY).any():
        raise ValueError("Candidate count or key mismatch")
    if z.duplicated(["season","week","player_id"]).any():raise ValueError("Ambiguous player-week")
    # Rebuild outcome labels from three recorded weekly scores.
    a=z[["actual_w0","actual_w1","actual_w2"]].to_numpy(float)
    known=np.isfinite(a)
    hits=known&(a>=z.position.map(THRESHOLD).to_numpy()[:,None])
    if not np.array_equal(hits.sum(axis=1)>=2,z.documented_breakout):
        raise ValueError("Breakout label mismatch")
    if not np.array_equal((hits.sum(axis=1)<2)&(hits.sum(axis=1)+3-known.sum(axis=1)>=2),z.unresolved_possible):
        raise ValueError("Unknown label mismatch")
    if not np.allclose(np.nansum(a,axis=1),z.recorded_points):raise ValueError("Recorded total mismatch")
    # Reproduce all primary model choices, using no outcome fields.
    orig=picks[picks.pool.eq("all")&picks.model.isin(METHODS)].copy()
    for method in METHODS:
        base=z.sort_values(method,ascending=False,kind="stable")
        base=z.sort_values(["season","week","position",method,"player_id"],ascending=[True,True,True,False,True]).groupby(["season","week","position"]).head(3)
        a=orig[orig.model.eq(method)]
        j=a.merge(base,on=KEY,validate="one_to_one",suffixes=("_old","_new"))
        if len(j)!=len(a) or len(j)!=len(base):raise ValueError("Primary alert identity mismatch")
        if not j.documented_breakout_old.eq(j.documented_breakout_new).all() or not np.allclose(j.recorded_points_old,j.recorded_points_new):
            raise ValueError("Primary alert outcomes mismatch")
        for pos,c in j.groupby("position"):
            r=next(x for x in m["comparisons"] if x["pool"]=="all" and x["position"]==pos and x["model"]==method and x["span"]=="all")
            if len(c)!=r["n"] or int(c.documented_breakout_old.sum())!=r["hits"]:raise ValueError("Prior summary mismatch")
    # Reuse the original, verified preseason ADP board from the draft engine.
    market=draft.verified_inputs()[["season","pid","position","adp"]].copy()
    market=market[market.pid.notna()&market.adp.notna()].rename(columns={"pid":"player_id"})
    conflicts=market.duplicated(["season","player_id"],False)
    conflict_keys=market.loc[conflicts,["season","player_id"]].drop_duplicates()
    market=market[~conflicts]
    # Match on stable identity AND position. Do not infer unlisted=undrafted.
    z=z.merge(market,on=["season","player_id","position"],how="left",validate="many_to_one")
    z["market_band"]=np.select([z.adp.le(120),z.adp.between(120,180,inclusive="right"),z.adp.gt(180)],
                              ["adp_1_120","adp_121_180","adp_181_plus"],default="unknown")
    coverage=dict(source_candidate_rows=len(z),matched=int(z.adp.notna().sum()),unknown=int(z.adp.isna().sum()),
                  ambiguous_market_keys=len(conflict_keys),market_rows=len(market))
    return z,coverage


def choose(z,method,mode):
    # Deliberate whitelist: the decision layer cannot read outcome columns.
    fields=KEY+[method,"quiet","adp"]
    q=z[fields].copy()
    if mode=="quiet_cooldown":q=q[q.quiet]
    if mode=="late_cooldown":q=q[q.adp.gt(120)]
    last={}
    chosen=[]
    for (year,week,pos),g in q.groupby(["season","week","position"],sort=True):
        a=g.sort_values([method,"player_id"],ascending=[False,True])
        if mode in ("original","first_only"):
            for r in a.head(3).itertuples():
                key=(year,r.player_id)
                if mode=="first_only" and key in last:continue
                last[key]=week
                chosen.append((year,week,pos,r.player_id))
        else:
            # Once selected, a player is not a new acquisition for w..w+2.
            # Fill slots with next-highest eligible ranked players instead.
            n=0
            for r in a.itertuples():
                key=(year,r.player_id)
                if key in last and week-last[key]<3:continue
                last[key]=week
                chosen.append((year,week,pos,r.player_id))
                n+=1
                if n==3:break
    return pd.DataFrame(chosen,columns=KEY)


def self_test():
    q=pd.DataFrame([dict(season=2020,week=w,position="TE",player_id=f"p{i}",opportunity=10-i,recent_points=9-i,
            quiet=True,adp=130 if i else np.nan,documented_breakout=True,recorded_points=100.) for w in range(5,10) for i in range(9)])
    a=choose(q,"opportunity","cooldown")
    assert len(a)==15 and list(a[a.player_id.eq("p0")].week)==[5,8]
    assert len(choose(q,"opportunity","first_only"))==3
    assert "p0" not in set(choose(q,"opportunity","late_cooldown").player_id)
    for mode in MODES:
        pd.testing.assert_frame_equal(choose(q,"opportunity",mode),choose(q.assign(documented_breakout=False,recorded_points=-999),"opportunity",mode))
    print("ALERT_COOLDOWN_AND_OUTCOME_ISOLATION_PASS",flush=True)


def grade(z):
    parts=[]
    for mode in MODES:
        for method in METHODS:
            a=choose(z,method,mode)
            b=a.merge(z,on=KEY,validate="one_to_one")
            if len(a)!=len(b):raise ValueError("Dropped selected alert")
            if mode.endswith("cooldown"):
                gap=b.sort_values("week").groupby(["season","player_id"]).week.diff()
                if gap.dropna().lt(3).any():raise ValueError("Overlapping acquisition windows")
            b["mode"]=mode;b["model"]=method
            b["one_week_lead"]=(b.documented_breakout&b.quiet&b.actual_w0.notna()&b.actual_w0.lt(b.position.map(THRESHOLD))&
                              b.actual_w1.ge(b.position.map(THRESHOLD))&b.actual_w2.ge(b.position.map(THRESHOLD)))
            parts.append(b)
    return pd.concat(parts,ignore_index=True)


def measures(a):
    if a.empty:return dict(n=0,hits=0,hit_rate=None,unknown_possible=0,mean_points=None,unique_player_seasons=0,unique_successful_player_seasons=0,
                          quiet_hits=0,clean_week_ahead=0,complete_outcomes=0,late_known=0,market_unknown=0)
    hits=a[a.documented_breakout]
    return dict(n=len(a),hits=len(hits),hit_rate=float(a.documented_breakout.mean()),
        unknown_possible=int(a.unresolved_possible.sum()),mean_points=float(a.recorded_points.mean()),
        unique_player_seasons=len(a[["season","player_id"]].drop_duplicates()),
        unique_successful_player_seasons=len(hits[["season","player_id"]].drop_duplicates()),
        quiet_hits=int((a.quiet&a.documented_breakout).sum()),clean_week_ahead=int(a.one_week_lead.sum()),
        complete_outcomes=int(a.observed_games.eq(3).sum()),late_known=int(a.adp.gt(120).sum()),market_unknown=int(a.adp.isna().sum()))


def compare(a,z):
    out=[]
    for (mode,model),g in a.groupby(["mode","model"]):
        for pos in ["ALL",*prev.POSITIONS]:
            h=g if pos=="ALL" else g[g.position.eq(pos)]
            for span,j in [("all",h),("2023_25",h[h.season.ge(2023)]),*[(str(y),c) for y,c in h.groupby("season")]]:
                out.append(dict(mode=mode,model=model,position=pos,span=span,**measures(j)))
    bands=[]
    for (mode,model,band),g in a.groupby(["mode","model","market_band"]):
        if mode not in ("first_only","cooldown"):continue
        bands.append(dict(mode=mode,model=model,market_band=band,**measures(g)))
    overlap=[]
    for mode,g in a.groupby("mode"):
        for pos in ["ALL",*prev.POSITIONS]:
            h=g if pos=="ALL" else g[g.position.eq(pos)]
            eligible=z if pos=="ALL" else z[z.position.eq(pos)]
            if mode=="quiet_cooldown":eligible=eligible[eligible.quiet]
            if mode=="late_cooldown":eligible=eligible[eligible.adp.gt(120)]
            universe=set(zip(eligible.loc[eligible.documented_breakout,"season"],eligible.loc[eligible.documented_breakout,"player_id"]))
            sets={}
            for method,j in h[h.documented_breakout].groupby("model"):
                sets[method]=set(zip(j.season,j.player_id))
            o=sets.get("opportunity",set());p=sets.get("recent_points",set())
            overlap.append(dict(mode=mode,position=pos,eligible_documented_player_seasons=len(universe),
                both=len(o&p),opportunity_only=len(o-p),recent_only=len(p-o),neither=len(universe-(o|p))))
    return out,bands,overlap


def examples(a):
    # Illustrations, not a random sample: best recorded totals among clean
    # one-week lead late-ADP hits and low-scoring fully observed failures.
    pool=a[(a["mode"]=="late_cooldown") & (a.model=="opportunity")].copy()
    ref=a[(a["mode"]=="late_cooldown") & (a.model=="recent_points")]
    earliest=ref.groupby(["season","player_id"]).week.min()
    pool["recent_first_week"]=[earliest.get((y,p),np.nan) for y,p in zip(pool.season,pool.player_id)]
    rows=[]
    for pos,g in pool.groupby("position"):
        # Candidate was quiet, week of alert had a below-threshold score,
        # then two subsequent weeks had documented starter-level production.
        q=g[g.one_week_lead&(g.recent_first_week.isna()|g.recent_first_week.gt(g.week))]
        success=q.sort_values(["recorded_points","season","week","player_id"],ascending=[False,True,True,True]).head(2)
        failure=g[~g.documented_breakout&g.observed_games.eq(3)&g.quiet].sort_values(["recorded_points","season","week","player_id"]).head(1)
        for label,j in [("selected_strong_cases",success),("selected_weak_case",failure)]:
            for r in j.itertuples():
                rows.append(dict(kind=label,position=pos,name=r.name,season=int(r.season),alert_week=int(r.week),team=r.team,adp=float(r.adp),
                    recent_points=float(r.recent_points),max_recent=float(r.max_recent),opportunity=float(r.opportunity),
                    weekly_scores=[float(r.actual_w0),float(r.actual_w1),float(r.actual_w2)],
                    recent_baseline_first_week=None if pd.isna(r.recent_first_week) else int(r.recent_first_week)))
    return rows


def main():
    self_test();OUT.mkdir(exist_ok=True)
    z,coverage=verified()
    a=grade(z)
    out,bands,overlap=compare(a,z)
    sample=examples(a)
    result=dict(experiment="FI-WAIVER-002",status="RETROSPECTIVE_ALERT_AND_MARKET_PROXY",
        source_waiver_run=49864045490,source_role_run=49859236730,known_market_cutoff=120,
        source_identity_replayed=True,outcome_isolation_passed=True,coverage=coverage,
        summaries=out,market_bands=bands,successful_player_season_overlap=overlap,examples=sample,
        limits=["No contemporaneous weekly roster ownership or real transactions; known ADP >120 is preseason mock price only.",
                "First-only reports the first original ranked alert per player-season without backfill. Cooldown excludes previously selected players for the next two NFL weeks and backfills from eligible ranked candidates.",
                "Clean one-week lead requires preceding two recorded weeks below starter threshold, known below-threshold alert-week score, then two subsequent starter-level weeks. Does not prove exact first real-world breakout if earlier rows missing.",
                "Repeated player-seasons and overlapping league-wide outcomes are not independent. Unknown outcomes are not classified as proven misses.",
                "Late known ADP subset excludes unmapped and unlisted players; no claim of true undrafted status.",
                "Illustrative cases intentionally selected by maximum/minimum outcome, not representative evidence."])
    a.to_csv(OUT/"alerts.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("ALERT_AUDIT_RESULTS",json.dumps([x for x in out if x["position"]=="ALL" and x["span"]=="all"]),flush=True)

if __name__=="__main__":main()
