"""Pregame depth rank transitions at fixed Tuesday noon Eastern cutoff."""
import json
from pathlib import Path
import pandas as pd

def run(root=Path("fi_audit")):
    d=pd.read_parquet(root/"normalized/depth.parquet")
    s=pd.read_csv(root/"raw/schedule_2026.csv",low_memory=False)
    s=s[s.season.eq(2026)&s.game_type.eq("REG")&s.week.le(14)]
    p=pd.read_parquet(root/"normalized/players.parquet")
    d=d[d.gsis_id.notna() & d.pos_abb.isin(["QB","RB","WR","TE"])].copy()
    rows=[]
    for w,g in s.groupby("week"):
        first=pd.to_datetime(g.gameday).min()
        # Tuesday of the football week (Wednesday/Thursday through Monday).
        day=first-pd.Timedelta(days=(first.weekday()-1)%7)
        cutoff=(day+pd.Timedelta(hours=12)).tz_localize("America/New_York").tz_convert("UTC")
        teams=set(g.home_team)|set(g.away_team)
        for team in teams:
            a=d[d.team.eq(team)&d.snapshot_utc.lt(cutoff)]
            if a.empty: continue
            t=a.snapshot_utc.max()
            if cutoff-t>pd.Timedelta(days=7): continue
            old=a[a.snapshot_utc.lt(cutoff-pd.Timedelta(days=7))]
            if old.empty: continue
            ot=old.snapshot_utc.max()
            if cutoff-ot>pd.Timedelta(days=14): continue
            cur=a[a.snapshot_utc.eq(t)].groupby(["gsis_id","pos_abb"]).pos_rank.min()
            prev=old[old.snapshot_utc.eq(ot)].groupby(["gsis_id","pos_abb"]).pos_rank.min()
            for (pid,pos),rank in cur.items():
                if (pid,pos) not in prev: continue
                rows.append(dict(week=int(w),team=team,player_id=pid,position=pos,rank=int(rank),previous_rank=int(prev.loc[(pid,pos)]),snapshot=str(t),previous_snapshot=str(ot),cutoff=str(cutoff)))
    z=pd.DataFrame(rows)
    if z.empty: raise ValueError("No eligible snapshots")
    if z.duplicated(["week","team","player_id","position"]).any(): raise ValueError("Duplicate depth candidates")
    actual=p[["week","team","player_id","position","fantasy_points_ppr"]]
    z=z.merge(actual,on=["week","team","player_id","position"],how="left",validate="one_to_one")
    z["promoted"]=z["rank"]<z.previous_rank
    z["hit"]=z.fantasy_points_ppr.ge(15)
    results=[]
    for pos,g in z.groupby("position"):
        for label,q in [("promoted",g[g.promoted]),("unchanged",g[g["rank"].eq(g.previous_rank)]),("demoted",g[g["rank"].gt(g.previous_rank)])]:
            results.append(dict(position=pos,group=label,n=len(q),observed=int(q.fantasy_points_ppr.notna().sum()),hits=int(q.hit.sum()),hit_rate_all=float(q.hit.mean()) if len(q) else None))
    z.to_csv(root/"normalized/depth_candidates.csv",index=False)
    report={"experiment":"FI-DEPTH-001","results":results,"weeks":sorted(z.week.unique().tolist()),"limitations":["snapshot timestamps not independently certified","unobserved outcomes counted as nonhits not confirmed zero scores","rank changes may reflect slot changes especially WR","not league availability","unadjusted for prior production"]}
    (root/"normalized/depth_report.json").write_text(json.dumps(report,indent=2))
    print("DEPTH_REPORT",json.dumps(report))
if __name__=="__main__": run()
