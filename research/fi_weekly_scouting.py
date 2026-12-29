"""FI-PRODUCT-004: prior-only weekly scouting / claim comparison archive.
2024 W12 existing board; 2025 W12 frozen baseline, dated depth, prior archived errors.
No target-week labels or new model fitting.
"""
from pathlib import Path
import argparse, os, json, hashlib
import numpy as np
import pandas as pd
import fi_weekly_board as wb
import fi_draft_decisions as draft
import fi_season_replay as sr
from fi_player_scouting import team
from fi_season_acquisition import waiver_cutoff

POS=["QB","RB","WR","TE"]
KEY=["season","week","pid"]
W=12
CUT24=pd.Timestamp("2024-11-20T17:00:00Z")
CUT25=pd.Timestamp("2025-11-19T17:00:00Z")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check(p,rec):
    assert sha(p)==rec["sha256"],p
    return p
def age(d,cut):
    t=pd.to_datetime(d,errors="coerce")
    return np.nan if pd.isna(t) else cut.year-t.year-int((cut.month,cut.day)<(t.month,t.day))
def history(raw,board,year):
    """Prior 2 calendar weeks versus previous 2, record coverage explicit."""
    r=raw[raw.week.lt(W)&raw.position.isin(POS)].copy()
    r["team"]=r.team.map(team)
    r["opp"]=r.attempts+r.carries+r.targets
    r["weight_opp"]=np.where(r.position.eq("QB"),r.attempts+1.5*r.carries,.65*r.carries+1.5*r.targets)
    r["pid"]=r.player_id.astype(str)
    d={}
    for pid,g in r.groupby("pid"):
        d[pid]=g.sort_values("week")
    rows=[];historyrows=[]
    for x in board.itertuples():
        g=d.get(x.pid,r.iloc[0:0]);g=g[g.position.eq(x.position)]
        new=g[g.week.ge(W-2)];old=g[g.week.ge(W-4)&g.week.lt(W-2)]
        # Report calendar-week sums / counts, not zeros for absent records.
        row=dict(season=year,week=W,pid=x.pid,position=x.position,cutoff=x.cutoff,
            records_prior2=len(new),records_prev2=len(old),
            ppr_prior2=new.fantasy_points_ppr.mean() if len(new) else np.nan,
            ppr_prev2=old.fantasy_points_ppr.mean() if len(old) else np.nan,
            opp_prior2=new.opp.mean() if len(new) else np.nan,
            opp_prev2=old.opp.mean() if len(old) else np.nan,
            carries_prior2=new.carries.mean() if len(new) else np.nan,
            targets_prior2=new.targets.mean() if len(new) else np.nan,
            attempts_prior2=new.attempts.mean() if len(new) else np.nan,
            weekly30=int(g.fantasy_points_ppr.ge(30).sum()) if len(g) else np.nan,
            weekly40=int(g.fantasy_points_ppr.ge(40).sum()) if len(g) else np.nan)
        row["opp_change"]=row["opp_prior2"]-row["opp_prev2"] if len(new)==2 and len(old)==2 else np.nan
        rows.append(row)
        for h in g[g.week.ge(W-6)].itertuples():
            historyrows.append(dict(season=year,week=W,pid=x.pid,record_week=h.week,team=h.team,
                ppr=h.fantasy_points_ppr,attempts=h.attempts,carries=h.carries,targets=h.targets,opportunities=h.opp))
    # Prior team/position opportunity leaders, not a depth chart.
    room=r[r.week.ge(W-2)].groupby(["team","position","pid","player_display_name"],as_index=False).agg(
        recorded_opportunities=("opp","sum"),records=("week","nunique"))
    room["season"]=year;room["week"]=W
    room=room.sort_values(["team","position","recorded_opportunities","pid"],ascending=[True,True,False,True])
    return pd.DataFrame(rows),pd.DataFrame(historyrows),room

def chart_snapshot(raw,master):
    x=raw.copy()
    x["stamp"]=pd.to_datetime(x.dt,utc=True,errors="raise")
    x=x[x.stamp.lt(CUT25)].copy()
    x=x[x.stamp.eq(x.groupby("team").stamp.transform("max"))].copy()
    assert len(x)==2294 and x.team.nunique()==32 and x.stamp.lt(CUT25).all()
    c=master.dropna(subset="espn_id").set_index("espn_id").gsis_id;assert c.index.is_unique
    mapped=x.espn_id.map(c)
    mismatch=x.gsis_id.notna()&mapped.notna()&x.gsis_id.ne(mapped)
    # Source contradictions must remain unknown, not guessed.
    x["pid"]=x.gsis_id.fillna(mapped).where(~mismatch)
    x["key"]=np.where(x.pid.notna(),x.pid,"depth-espn:"+x.espn_id.astype(str))
    x["team"]=x.team.map(team);x["conflict"]=x.groupby("key").team.transform("nunique").gt(1)|mismatch
    cols=["key","pid","team","pos_grp","pos_abb","pos_name","pos_slot","pos_rank","player_name","dt","conflict"]
    return x[cols].sort_values(["team","pos_grp","pos_abb","pos_rank","pos_slot","key"]).reset_index(drop=True)

def new_board(role,raw,schedule,archive,chart):
    # Prior week features only: target and future scoring rows not supplied.
    f=wb.make_features(2025,role[role.season.eq(2025)],raw[raw.week.lt(W)],schedule)
    g=f[f.week.eq(W)].copy();assert len(g) and g.cutoff.nunique()==1 and pd.Timestamp(g.cutoff.iloc[0])==CUT25
    train=archive[(archive.model.eq("recent"))&archive.season.lt(2025)&archive.actual.notna()&archive.status.eq("scheduled_proxy")&archive.records.ge(2)]
    assert set(train.season)=={2021,2022,2023,2024}
    for c in ["projection","p20","p80","p90","residual_n","band_n"]:g[c]=np.nan
    cache={}
    for row in g.itertuples():
        if row.status!="scheduled_proxy" or row.records<2:continue
        point=row.recent;k=(row.position,int(np.floor(point/5)))
        if k not in cache:
            anchor=k[1]*5+2.5;v,weights,n,b=wb.residuals(train,"recent",anchor,row.position)
            cache[k]=(v-anchor,weights,n,b)
        err,weights,n,b=cache[k];v=np.round(err+point,10)
        g.loc[row.Index,["projection","p20","p80","p90","residual_n","band_n"]]=[point,wb.quantile(v,weights,.2),wb.quantile(v,weights,.8),wb.quantile(v,weights,.9),n,b]
    # No ranking for chart-only players who have no prior board record.
    known=set(g.pid)
    extra=[]
    for p,x in chart[chart.pos_abb.isin(POS)&~chart.key.isin(known)].groupby("key"):
        positions=x.pos_abb.unique()
        if len(positions)!=1:continue
        extra.append(dict(season=2025,week=W,cutoff=CUT25.isoformat(),pid=p,name=x.player_name.iloc[0],position=positions[0],status="needs_verification",last_record=0,records=0))
    g=pd.concat([g,pd.DataFrame(extra)],ignore_index=True)
    cols=["season","week","cutoff","pid","name","position","adp","team","opponent","status","last_record","records","recent_ppr","opportunity","defense_delta","role","matchup","p20","p80","p90","residual_n","band_n","projection"]
    g.loc[g.projection.isna(),["role","matchup"]]=np.nan
    assert g.pid.is_unique
    return g[cols].sort_values(["position","projection","pid"],ascending=[True,False,True]).reset_index(drop=True)

def build_profile(board,master,chart,raw,schedule,year):
    cut=CUT24 if year==2024 else CUT25
    p,rows,room=history(raw,board,year)
    bio=master[["gsis_id","birth_date","rookie_season","draft_year","draft_round","draft_pick","college_name","height","weight"]].rename(columns={"gsis_id":"pid"})
    p=p.merge(bio,on="pid",how="left",validate="one_to_one")
    p["age"]=p.birth_date.map(lambda v:age(v,cut))
    p["seasons_since_rookie"]=np.where(p.rookie_season.le(year),year-p.rookie_season,np.nan)
    p.loc[p.draft_year.gt(year),["draft_year","draft_round","draft_pick"]]=np.nan
    p.loc[p.rookie_season.gt(year),"rookie_season"]=np.nan
    p=p.merge(board[KEY+["team","status","name"]],on=KEY,validate="one_to_one")
    p=p.rename(columns={"team":"last_team"})
    # No historical 2024 depth publication timestamp in the archive.
    team_chart=[];ranks=[];stamps=[];statuses=[]
    for x in p.itertuples():
        c=chart[chart.key.eq(x.pid)&chart.pos_abb.eq(x.position)] if chart is not None else None
        if c is None:
            team_chart.append(None);ranks.append(None);stamps.append(None);statuses.append("no qualified dated chart");continue
        if c.empty or c.conflict.any() or c.team.nunique()!=1:
            team_chart.append(None);ranks.append(None);stamps.append(None);statuses.append("unmatched or conflicting chart");continue
        t=c.team.iloc[0];v=c.pos_rank.unique()
        team_chart.append(t);ranks.append(v[0] if len(v)==1 else None);stamps.append(c.dt.max())
        statuses.append("chart and prior team agree" if t==x.last_team else "chart vs prior team differs" if pd.notna(x.last_team) else "chart only; recent team unknown")
    p["chart_team"]=team_chart;p["chart_rank"]=ranks;p["chart_asof"]=stamps;p["chart_status"]=statuses
    p["schedule_team"]=p.chart_team.fillna(p.last_team)
    sc=schedule[schedule.season.eq(year)&schedule.game_type.eq("REG")&schedule.week.between(W,W+2)]
    mp={}
    for x in sc.itertuples():
        a,b=team(x.home_team),team(x.away_team);mp[(x.week,a)]=b;mp[(x.week,b)]=a
    for off in (0,1,2):
        p[f"week_{W+off}_opponent"]=[mp.get((W+off,t),"No scheduled game (verify)") if pd.notna(t) else None for t in p.schedule_team]
    p["schedule_evidence"]=np.where(p.chart_team.notna(),"dated chart team, schedule only",np.where(p.last_team.notna(),"last recorded team proxy","unknown"))
    return p.sort_values(KEY).reset_index(drop=True),rows.sort_values(KEY+["record_week"]).reset_index(drop=True),room.reset_index(drop=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--board24",default="data/fi_weekly_research/weekly-demo-2024-w12.csv");ap.add_argument("--output",default="fi_weekly_scouting");args=ap.parse_args()
    root=Path(args.source).resolve();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True);boardpath=Path(args.board24).resolve()
    os.chdir(root)
    assert sha(boardpath)=="a7d5c598b8a5a3deac00e31351ca5ac95036bea6f1951c805e3a56df6ab11044"
    b24=pd.read_csv(boardpath,dtype={"pid":str})
    old=Path("fi_draft_research");mf=json.loads((old/"summary.json").read_text())
    assert sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    master=pd.read_csv(check(old/"master.csv",mf["receipts"]["master.csv"]),low_memory=False)
    schedule=pd.read_csv(check(old/"schedule.csv",mf["receipts"]["schedule.csv"]),low_memory=False)
    back=Path("fi_draft_backfield_ci");rec=json.loads((back/"summary.json").read_text())
    assert rec==json.loads(Path("data/fi_draft_research/backfield-run-50849960133-1.json").read_text())
    depthfile=check(back/"depth_raw/depth_charts_2025.csv.gz",next(x["receipt"] for x in rec["depth_audit"] if x["season"]==2025))
    rawchart=pd.read_csv(depthfile,low_memory=False);chart=chart_snapshot(rawchart,master)
    # All post-cutoff names may be changed, no effect.
    mod=rawchart.copy();mod.loc[pd.to_datetime(mod.dt,utc=True).ge(CUT25),"player_name"]="FUTURE"
    pd.testing.assert_frame_equal(chart,chart_snapshot(mod,master))
    role=draft.verified_inputs()
    archive=pd.read_csv("fi_weekly_board/weekly_replay.csv.gz",dtype={"pid":str})
    assert len(archive)==72603 and set(archive.season)=={2021,2022,2023,2024}
    r24=sr.load_weeks(2024);r25=sr.load_weeks(2025)
    b25=new_board(role,r25,schedule,archive,chart)
    # Test outcome mutation, all W12+ raw information is ignored.
    mut=r25.copy();mut.loc[mut.week.ge(W),["fantasy_points_ppr","attempts","carries","targets"]]=99999
    pd.testing.assert_frame_equal(b25,new_board(role,mut,schedule,archive,chart))
    p24,h24,l24=build_profile(b24,master,None,r24,schedule,2024)
    p25,h25,l25=build_profile(b25,master,chart,r25,schedule,2025)
    for x,y in zip(build_profile(b25,master,chart,mut,schedule,2025),(p25,h25,l25)):pd.testing.assert_frame_equal(x,y)
    files={"weekly-board-2025-w12.csv":b25,"profiles.csv":pd.concat([p24,p25],ignore_index=True),
           "recent-history.csv":pd.concat([h24,h25],ignore_index=True),"prior-room-usage.csv":pd.concat([l24,l25],ignore_index=True),
           "depth-2025-w12.csv":chart}
    for name,q in files.items():q.to_csv(out/name,index=False,float_format="%.5f")
    print("COVERAGE",[(y,len(b),int(b.projection.notna().sum()),int(p.age.notna().sum()),int(p.chart_asof.notna().sum())) for y,b,p in [(2024,b24,p24),(2025,b25,p25)]])
    report=dict(experiment="FI-PRODUCT-004",status="HISTORICAL_DISPLAY_ONLY",source_weekly_run=52228450016,source_depth_run=50849960133,
        cutoff24=str(CUT24),cutoff25=str(CUT25),snapshot25_min=chart.dt.min(),snapshot25_max=chart.dt.max(),
        boards={str(y):dict(players=len(b),ranked=int(b.projection.notna().sum()),age=int(p.age.notna().sum()),
          dated_depth=int(p.chart_asof.notna().sum()),chart_status=p.chart_status.value_counts().to_dict(),
          four_record_change=int(p.opp_change.notna().sum())) for y,b,p in [(2024,b24,p24),(2025,b25,p25)]},
        chart_entries=len(chart),chart_teams=chart.team.nunique(),future_mutation="PASS",
        source_depth_sha256=sha(depthfile),file_sha256={n:sha(out/n) for n in files})
    (out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
