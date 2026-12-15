"""Replicate fixed workload + snap thresholds across historical seasons."""
import json
from pathlib import Path
from urllib.request import urlretrieve
import pandas as pd

def run(root=Path("fi_audit")):
    raw=root/"raw"
    m=pd.read_csv(raw/"players_master.csv",low_memory=False)
    x=m[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)]
    results=[]; audits=[]
    for season in [2022,2023,2024,2025,2026]:
        path=raw/f"snaps_{season}.csv"
        if not path.exists(): urlretrieve(f"https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{season}.csv",path)
        s=pd.read_csv(path,low_memory=False).merge(x,left_on="pfr_player_id",right_on="pfr_id",how="left",validate="many_to_one")
        keys=["game_id","gsis_id"]
        s=s[s.gsis_id.notna() & ~s.duplicated(keys,False)]
        p=pd.read_csv(raw/(f"replication_{season}.csv" if season<2026 else "players_week_2026.csv"),low_memory=False)
        p=p[p.season_type.eq("REG") & p.week.le(14) & p.player_id.notna() & p.position.isin(["RB","WR","TE"])].copy()
        p=p.merge(s[keys+["offense_pct"]],left_on=["game_id","player_id"],right_on=keys,how="left",validate="one_to_one").sort_values(["player_id","week"])
        p["opp"]=p.targets+p.carries.where(p.position.eq("RB"),0)
        g=p.groupby("player_id")
        p["prior_avg"]=g.fantasy_points_ppr.transform(lambda x:x.shift().expanding(min_periods=4).mean())
        p["older_opp"]=g.opp.transform(lambda x:x.shift(3).expanding(min_periods=2).mean())
        p["recent_opp"]=g.opp.transform(lambda x:x.shift().rolling(2,min_periods=2).mean())
        p["recent_snap"]=g.offense_pct.transform(lambda x:x.shift().rolling(2,min_periods=2).mean())
        audits.append(dict(season=season,rows=len(p),matched=int(p.offense_pct.notna().sum())))
        p=p[(p.prior_avg<12)&(p.older_opp>=1)].copy()
        p["hit"]=p.fantasy_points_ppr>=15
        for pos,a in p.groupby("position"):
            a=a[a.recent_opp>=(12 if pos=="RB" else 5)]
            b=a[a.recent_snap.notna()]
            for threshold in [.4,.6,.8]:
                q=b[b.recent_snap>=threshold]
                results.append(dict(season=season,position=pos,snap=threshold,n=len(q),hits=int(q.hit.sum()),control_n=len(b),control_hits=int(b.hit.sum()),missing_history=len(a)-len(b)))
    report={"experiment":"FI-SNAP-001-R","audits":audits,"results":results,"limitations":["retrospective observed games","current identity crosswalk","publication timing not certified","matched history control only"]}
    (root/"normalized/snap_replication_report.json").write_text(json.dumps(report,indent=2))
    print("SNAP_REPLICATION_REPORT",json.dumps(report))
if __name__=="__main__": run()
