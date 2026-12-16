"""Grade an immutable FI-WAIVER-003 snapshot after its complete horizon.

No revised rankings. Missing player-week records are unresolved, not proven DNP.
"""
import argparse
from pathlib import Path
import json
import hashlib
import pandas as pd
import numpy as np
import fi_waiver_capture as cap
import fi_waiver_breakouts as w

def verify(path):
    s=json.loads(path.read_text())
    m=s["manifest"]
    if m["experiment"]!="FI-WAIVER-003" or m["horizon_weeks"]!=m["end_week"]-m["week"]+1:raise ValueError("Invalid archived horizon")
    freeze=cap.utc(m["frozen_at_utc"]);cutoff=cap.utc(m["pre_first_game_cutoff_utc"])
    if freeze>=cutoff or any(cap.utc(x["received_at_utc"])>freeze for x in m["source_receipts"].values()):raise ValueError("Invalid pregame source timing")
    z=pd.DataFrame(s["candidates"])
    if z.player_id.duplicated().any() or len(z)!=m["candidates"] or any(c.startswith("actual") or c=="documented_breakout" for c in z):raise ValueError("Invalid candidate identity or outcome field")
    for col in ["percent_owned","percent_started","percent_change","espn_id"]:
        z[col]=pd.to_numeric(z[col],errors="coerce")
    recomputed=cap.clean(cap.ranks(z,bool(m["league_intake"])))
    if recomputed!=s["rankings"]:raise ValueError("Frozen rankings mismatch")
    return s


def grade(snapshot,schedule,players,asof):
    m=snapshot["manifest"];y=m["season"];week=m["week"];end=m["end_week"]
    s=schedule[schedule.season.eq(y)&schedule.game_type.eq("REG")&schedule.week.between(week,end)].copy()
    times=pd.to_datetime(s.gameday.astype(str)+" "+s.gametime.astype(str),format="%Y-%m-%d %H:%M",errors="coerce")
    s["kickoff_utc"]=times.dt.tz_localize("America/New_York",ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
    complete=[]
    for j in range(week,end+1):
        g=s[s.week.eq(j)]
        if not g.empty and g.kickoff_utc.notna().all() and g[["home_score","away_score"]].notna().all().all() and cap.utc(asof)>=g.kickoff_utc.max()+pd.Timedelta(hours=12):
            complete.append(j)
    if len(complete)!=m["horizon_weeks"]:
        return dict(status="PENDING_FULL_HORIZON",complete_weeks=complete,expected_weeks=list(range(week,end+1)),rankings_graded=0)
    p=w.player_rows(players,y)
    p=p[p.week.between(week,end)]
    wide=p.pivot(index="player_id",columns="week",values="fantasy_points_ppr").reindex(columns=range(week,end+1))
    z=pd.DataFrame(snapshot["rankings"])
    v=wide.reindex(z.player_id).to_numpy(float)
    known=np.isfinite(v)
    hits=(known&(v>=z.position.map(w.STARTER).to_numpy()[:,None])).sum(axis=1)
    z["recorded_points"]=np.nansum(v,axis=1)
    z["known_weeks"]=known.sum(axis=1)
    z["documented_breakout"]=hits>=2
    z["unresolved_possible"]=(hits<2)&(hits+m["horizon_weeks"]-known.sum(axis=1)>=2)
    for k,j in enumerate(range(week,end+1)):z[f"actual_w{j}"]=v[:,k]
    summaries=[]
    for (pool,model),g in z.groupby(["pool","model"]):
        for pos in ("ALL",*w.POSITIONS):
            q=g if pos=="ALL" else g[g.position.eq(pos)]
            if q.empty:continue
            summaries.append(dict(pool=pool,model=model,position=pos,n=len(q),
                documented_breakouts=int(q.documented_breakout.sum()),unresolved_possible=int(q.unresolved_possible.sum()),
                all_weeks_recorded=int(q.known_weeks.eq(m["horizon_weeks"]).sum()),
                mean_recorded_points=float(q.recorded_points.mean())))
    return cap.clean(dict(status="GRADED_RECORDED_OUTCOMES",complete_weeks=complete,rankings_graded=len(z),summaries=summaries,rows=z.to_dict("records"),
        limitations=["Two documented starter-level weeks in the frozen horizon; missing rows are not confirmed failures.",
        "Market-only rankings are not verified league pickups. No roster transactions or head-to-head wins inferred.",
        "No re-estimation or reranking after outcomes."]))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    a=verify(args.archive);m=a["manifest"]
    root=args.out.parent/"grade_raw";root.mkdir(parents=True,exist_ok=True)
    sp=root/"schedule.csv";pp=root/"stats.csv"
    sr=cap.get(w.URL+"schedules/games.csv",sp)
    pr=cap.get(w.URL+f"stats_player/stats_player_week_{m['season']}.csv",pp)
    asof=cap.now()
    result=grade(a,pd.read_csv(sp,low_memory=False),pd.read_csv(pp,low_memory=False),asof)
    result.update(experiment="FI-WAIVER-003-GRADE",archive_sha256=hashlib.sha256(args.archive.read_bytes()).hexdigest(),
                  archive_frozen_at_utc=m["frozen_at_utc"],graded_at_utc=asof.isoformat(),sources={"schedule":sr,"stats":pr})
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},allow_nan=False),flush=True)

if __name__=="__main__":main()
