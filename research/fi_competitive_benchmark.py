"""FI-BENCH-002: immutable projection and market comparator audit; no reranking.

The Week 15 inputs were frozen before kickoff; this additional evaluation
protocol was established after the week began, without consulting outcomes.
Do not interpret it as a preregistered Week 15 performance experiment.
"""
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd

FIXED = {
    "projection": ("data/fi_benchmark_archive/run-49718876302-1.json","caf1ffbf9cad2508a6d8590ace3eb4da3456db869553f5855ec01985b8e360c0"),
    "fi": ("data/fi_forward_archive/run-49717840349-1.json","e079c903ed3e2174714324293db95faf08c28aa48662c6cb8dcb050bfeb4c016"),
    "waiver": ("data/fi_waiver_forward/run-49905684999-1.json","528e1e737a17a4733b9c8655bcbed5a4d0984199daa12599b237cfa7f9a6ad63"),
}
MODELS = ["decision_projection", "espn_ppr", "baseline", "component"]
MARKET_MODELS = ["opportunity", "recent_points", "percent_owned", "percent_change"]
STARTER = {"RB":12,"WR":12,"TE":10}

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def load_fixed(root):
    out={}
    for k,(p,expected) in FIXED.items():
        f=root/p
        if sha(f)!=expected: raise ValueError(f"Archive hash mismatch: {k}")
        out[k]=json.loads(f.read_bytes())
    return out

def utc(x):
    t=pd.Timestamp(x)
    if pd.isna(t) or t.tzinfo is None: raise ValueError("UTC timestamp required")
    return t.tz_convert("UTC")

def inputs(a):
    b=a["projection"]; f=a["fi"]; w=a["waiver"]; m=b["manifest"]
    if m["fi_archive_sha256"]!=FIXED["fi"][1]: raise ValueError("FI linkage mismatch")
    z=pd.DataFrame(b["players"]); original=pd.DataFrame(f["candidates"])
    keys=["season","week","game_id","pid","team","position","kickoff_utc"]
    v=z.merge(original,on=keys,how="outer",validate="one_to_one",suffixes=("","_fi"),indicator=True)
    if len(v)!=m["eligible"] or not v._merge.eq("both").all(): raise ValueError("Identity mismatch")
    for field in ["decision_projection","frozen_projection","baseline","component"]:
        if not v[field].eq(v[field+"_fi"]).all(): raise ValueError("FI prediction mismatch")
    z=z[z.status.eq("matched")].copy()
    if len(z)!=m["matched"] or not np.isfinite(z[MODELS].to_numpy(float)).all(): raise ValueError("Match or finite values mismatch")
    for r in z.to_dict("records"):
        if (utc(r["fi_frozen_at"])!=utc(m["fi_frozen_at"])
          or utc(r["espn_received_at"])!=utc(m["source"]["received_at"])
          or abs(utc(r["fi_frozen_at"])-utc(r["espn_received_at"]))>pd.Timedelta(minutes=60)
          or max(utc(r["fi_frozen_at"]),utc(r["espn_received_at"]))>utc(r["kickoff_utc"])-pd.Timedelta(minutes=15)):
            raise ValueError("Pregame timing mismatch")
    wm=w["manifest"]; freeze=utc(wm["frozen_at_utc"])
    if freeze>=utc(wm["pre_first_game_cutoff_utc"]) or any(utc(r["received_at_utc"])>freeze for r in wm["source_receipts"].values()): raise ValueError("Waiver timing mismatch")
    q=pd.DataFrame(w["candidates"])
    if q.player_id.duplicated().any(): raise ValueError("Duplicate waiver identity")
    q=q[q.market_status.eq("matched")&q.percent_owned.le(30)].copy()
    if len(q)!=wm["matched_low_ownership"] or not np.isfinite(q[MARKET_MODELS].to_numpy(float)).all(): raise ValueError("Incomplete common market pool")
    shortlist=[]
    for pos,g in q.groupby("position"):
        for method in MARKET_MODELS:
            picks=g.sort_values([method,"player_id"],ascending=[False,True]).head(3)
            if method in ["opportunity","recent_points"]:
                frozen=[r["player_id"] for r in w["rankings"] if r["pool"]=="market_low_ownership" and r["position"]==pos and r["model"]==method]
                if frozen!=picks.player_id.tolist(): raise ValueError("Frozen waiver selections changed")
            for rank,r in enumerate(picks.to_dict("records"),1):
                shortlist.append(dict(model=method,rank=rank,position=pos,player_id=r["player_id"],name=r["name"],percent_owned=r["percent_owned"],percent_change=r["percent_change"]))
    return z,q,pd.DataFrame(shortlist)

def pair_index(g,close_on):
    i,j=np.triu_indices(len(g),1)
    p=g[close_on].to_numpy()
    return i[abs(p[i]-p[j])<=5],j[abs(p[i]-p[j])<=5]

def groups(z):
    yield "ALL",z
    yield from z.groupby("position")
    yield "FLEX",z[z.position.ne("QB")]

def audit(z,q,short):
    summary=[]
    pairs=[]
    for name,g in groups(z):
        delta=g.decision_projection-g.espn_ppr
        summary.append(dict(group=name,n=len(g),mean_absolute_disagreement=float(delta.abs().mean()),
                            fi_higher_3_plus=int(delta.ge(3).sum()),espn_higher_3_plus=int(delta.le(-3).sum())))
        if name=="ALL": continue
        for basis in ["espn_ppr","baseline"]:
            i,j=pair_index(g,basis); f=g.decision_projection.to_numpy(); e=g.espn_ppr.to_numpy()
            strict=(f[i]-f[j])*(e[i]-e[j])<0
            pairs.append(dict(group=name,close_on=basis,pairs=len(i),strict_reversals=int(strict.sum())))
    sets={k:set(g.player_id) for k,g in short.groupby("model")}
    return dict(projection_rows=summary,close_pair_disagreement=pairs,market_candidates_by_position=q.groupby("position").size().to_dict(),
                market_shortlist_overlap={m:len(sets["opportunity"]&sets[m]) for m in MARKET_MODELS},
                opportunity_only_vs_both_market_signals=sorted(sets["opportunity"]-(sets["percent_owned"]|sets["percent_change"])),
                shortlist=short.to_dict("records"))

def complete(schedule,season,week,asof,hours):
    s=schedule[schedule.season.eq(season)&schedule.game_type.eq("REG")&schedule.week.eq(week)].copy()
    t=pd.to_datetime(s.gameday.astype(str)+" "+s.gametime.astype(str),format="%Y-%m-%d %H:%M",errors="coerce").dt.tz_localize("America/New_York",ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
    return not s.empty and not s.game_id.duplicated().any() and t.notna().all() and s[["home_score","away_score"]].notna().all().all() and utc(asof)>=t.max()+pd.Timedelta(hours=hours)

def grade_projection(z,schedule,players,asof):
    from fi_benchmark_capture import ACTUAL_SCORE
    season=int(z.season.iloc[0]); week=int(z.week.iloc[0])
    games=schedule[schedule.season.eq(season)&schedule.game_type.eq("REG")&schedule.week.eq(week)]
    if not set(z.game_id).issubset(set(games.game_id)): raise ValueError("Missing frozen game")
    if len(games)!=16 or not complete(schedule,season,week,asof,24): return dict(status="PENDING_FULL_WEEK",matched=len(z),graded=0)
    p=players[players.player_id.notna()&players.game_id.isin(z.game_id)].copy()
    if p.duplicated(["game_id","player_id"]).any(): raise ValueError("Duplicate outcome identity")
    if not set(ACTUAL_SCORE).issubset(p): raise ValueError("Missing scoring fields")
    p["actual"]=sum(pd.to_numeric(p[k],errors="coerce")*v for k,v in ACTUAL_SCORE.items())
    v=z.merge(p[["game_id","player_id","team","actual"]].rename(columns={"player_id":"pid","team":"actual_team"}),on=["game_id","pid"],how="left",validate="one_to_one")
    v=v[v.team.eq(v.actual_team)&np.isfinite(v.actual)].copy()
    results=[]; pair_results=[]
    for name,g in groups(v):
        if g.empty:continue
        for m in MODELS:
            error=g[m]-g.actual
            results.append(dict(group=name,model=m,n=len(g),mae=float(error.abs().mean()),rmse=float(np.sqrt((error**2).mean())),bias=float(error.mean())))
        if name=="ALL":continue
        for basis in ["espn_ppr","baseline"]:
            i,j=pair_index(g,basis)
            a=g.actual.to_numpy(); f=g.decision_projection.to_numpy(); e=g.espn_ppr.to_numpy()
            keep=a[i]!=a[j];i,j=i[keep],j[keep]
            if not len(i): continue
            delta=a[i]-a[j]; reverse=(f[i]-f[j])*(e[i]-e[j])<0
            row=dict(group=name,close_on=basis,n=len(i),strict_reversals=int(reverse.sum()),fi_wins_on_reversals=int(((f[i]-f[j])*delta>0)[reverse].sum()))
            for m in MODELS:
                pred=g[m].to_numpy(); d=pred[i]-pred[j]; acc=np.where(d==0,.5,(d*delta>0).astype(float))
                row[m]={"accuracy":float(acc.mean()),"mean_regret":float(((1-acc)*abs(delta)).mean())}
            pair_results.append(row)
    return dict(status="GRADED_RECORDED_ONLY" if len(v) else "NO_RESOLVED_OUTCOMES",matched=len(z),graded=len(v),unresolved=len(z)-len(v),results=results,pair_results=pair_results)

def grade_market(short,manifest,schedule,players,asof):
    season=manifest["season"]; weeks=list(range(manifest["week"],manifest["end_week"]+1))
    completed=[w for w in weeks if complete(schedule,season,w,asof,24)]
    if completed!=weeks:return dict(status="PENDING_FULL_HORIZON",complete_weeks=completed,expected_weeks=weeks,graded=0)
    p=players[players.season.eq(season)&players.week.isin(weeks)&players.player_id.notna()].copy()
    if p.duplicated(["week","player_id"]).any():raise ValueError("Ambiguous player/week outcomes")
    wide=p.pivot(index="player_id",columns="week",values="fantasy_points_ppr").reindex(columns=weeks)
    v=wide.reindex(short.player_id).to_numpy(float); known=np.isfinite(v)
    count=(known&(v>=short.position.map(STARTER).to_numpy()[:,None])).sum(axis=1)
    q=short.assign(hits=count,recorded_points=np.nansum(v,axis=1),known_weeks=known.sum(axis=1))
    q["breakout"]=q.hits.ge(2)
    q["unresolved_possible"]=q.hits.lt(2)&(q.hits+len(weeks)-q.known_weeks).ge(2)
    results=[]
    for m,g in q.groupby("model"):
        results.append(dict(model=m,n=len(g),documented_breakouts=int(g.breakout.sum()),unresolved_possible=int(g.unresolved_possible.sum()),all_weeks_recorded=int(g.known_weeks.eq(len(weeks)).sum()),mean_recorded_points=float(g.recorded_points.mean())))
    return dict(status="GRADED_RECORDED_ONLY",complete_weeks=completed,graded=len(q),results=results,rows=q.to_dict("records"))

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--out",type=Path,required=True);p.add_argument("--grade",action="store_true");a=p.parse_args()
    frozen=load_fixed(a.root); z,q,short=inputs(frozen)
    result=dict(experiment="FI-BENCH-002",archive_hashes={k:v[1] for k,v in FIXED.items()},audit=audit(z,q,short),
        protocol_caveat="Week 15 inputs frozen before kickoff, additional evaluation protocol defined after first kickoff without consulting outcomes. Descriptive, not a preregistered prospective performance protocol.",
        limitations=["ESPN raw stats rescored, not verified UI projection; global market fields, not league availability.","Overlapping pairs and selection sets are dependent; no win-rate or statistical significance claim.","Missing outcomes remain unresolved; projection scoring and waiver PPR differ.","Three-point disagreement and five-point close gap are descriptive fixed thresholds."])
    if a.grade:
        import fi_participation_audit as pa
        raw=a.out.parent/"raw";raw.mkdir(parents=True,exist_ok=True)
        sp=raw/"schedule.csv";pp=raw/"players.csv";sr=pa.retrieve_now("schedules/games.csv",sp)
        schedule=pd.read_csv(sp,low_memory=False); asof=utc(sr["received_at"])
        season=frozen["projection"]["manifest"]["season"];week=frozen["projection"]["manifest"]["week"]
        manifest=frozen["waiver"]["manifest"]
        # Don't even retrieve outcomes before a full target window is score-final.
        if complete(schedule,season,week,asof,24):
            pr=pa.retrieve_now(f"stats_player/stats_player_week_{season}.csv",pp);players=pd.read_csv(pp,low_memory=False)
        else:
            players=pd.DataFrame();pr=None
        result.update(projection_grade=grade_projection(z,schedule,players,asof),market_grade=grade_market(short,manifest,schedule,players,asof),receipts={"schedule":sr,"player_stats":pr})
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k!="audit"},allow_nan=False))
if __name__=="__main__":main()
