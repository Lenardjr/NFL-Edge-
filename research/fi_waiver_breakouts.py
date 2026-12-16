"""FI-WAIVER-001: completed-week, low-recent-rank breakout proxy research.

No historical fantasy ownership/roster transactions. A low recent scoring
rank is a synthetic screening proxy, not verified free agency. Predict
recorded production over the next three NFL calendar weeks, not games played.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib
import json
import numpy as np
import pandas as pd

ROOT=Path("fi_waiver_research")
URL="https://github.com/nflverse/nflverse-data/releases/download/"
YEARS=range(2018,2026)
POSITIONS=("RB","WR","TE")
RANK_LIMIT={"RB":30,"WR":36,"TE":12}
STARTER={"RB":12.,"WR":12.,"TE":10.}
SPIKE={"RB":15.,"WR":15.,"TE":12.}
MODELS=("last_points","recent_points","opportunity","role_growth","production_gap")
TOP_K=3
FEATURES=["player_id","position","name","team","prior_rank","history_rows","recent_rows","max_recent","quiet","last_points","recent_points","opportunity","opportunity_change","role_growth","production_gap","snap_history_complete","snap_recent","snap_change","snap_role"]


def download(path,relative):
    started=datetime.now(timezone.utc)
    with urlopen(Request(URL+relative,headers={"User-Agent":"NFL-Edge-FI-research"}),timeout=120) as r:
        data=r.read(80_000_001); resolved=r.geturl()
    if len(data)>80_000_000:raise ValueError("Source too large")
    path.write_bytes(data)
    return dict(url=URL+relative,resolved_url=resolved,started_at=started.isoformat(),
                received_at=datetime.now(timezone.utc).isoformat(),sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))


def player_rows(raw,year):
    required={"player_id","position","season","season_type","week","team","fantasy_points_ppr","carries","targets"}
    if not required.issubset(raw):raise ValueError("Missing player fields "+str(required-set(raw)))
    p=raw[raw.season.eq(year)&raw.season_type.eq("REG")&raw.position.isin(POSITIONS)&raw.player_id.notna()].copy()
    if p.duplicated(["player_id","week"]).any():raise ValueError(f"Duplicate scoring keys {year}")
    if not np.isfinite(p[["fantasy_points_ppr","carries","targets"]].astype(float).to_numpy()).all():raise ValueError("Nonfinite scoring data")
    if p[["carries","targets"]].lt(0).any().any():raise ValueError("Negative opportunities")
    names=next((x for x in ["player_display_name","player_name","name"] if x in p),None)
    p["name"]=p[names].fillna(p.player_id) if names else p.player_id
    return p[["player_id","position","name","team","week","fantasy_points_ppr","carries","targets"]].copy()


def snap_rows(raw,master,year):
    needed={"pfr_player_id","season","game_type","week","team","offense_snaps"}
    if not needed.issubset(raw):raise ValueError("Missing snap fields "+str(needed-set(raw)))
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    s=raw[raw.season.eq(year)&raw.game_type.eq("REG")].merge(x,left_on="pfr_player_id",right_on="pfr_id",how="left",validate="many_to_one")
    q=s[s.gsis_id.notna()].rename(columns={"gsis_id":"player_id"})
    duplicate=q.duplicated(["player_id","week"],False)
    q=q[~duplicate].copy()
    q["offense_snaps"]=pd.to_numeric(q.offense_snaps,errors="coerce")
    q=q[q.offense_snaps.notna()&q.offense_snaps.ge(0)]
    return q[["player_id","week","team","offense_snaps"]],dict(source_rows=len(s),mapped=int(s.gsis_id.notna().sum()),ambiguous_rows=int(duplicate.sum()),valid_rows=len(q))


def pct(g,col):
    return g.groupby("position")[col].rank(method="average",pct=True)


def features(p,s,week):
    # First operation filters by time. Candidate identity, team, ranking,
    # scoring and role data all come from rows strictly earlier than week.
    h=p[p.week.ge(week-4)&p.week.lt(week)].copy()
    if h.empty:return pd.DataFrame(columns=FEATURES)
    assert h.week.max()<week
    h["opp"]=.65*h.carries+1.5*h.targets
    recent=h[h.week.ge(week-2)]
    old=h[h.week.lt(week-2)]
    latest=h.sort_values(["player_id","week"]).groupby("player_id").tail(1).set_index("player_id")
    a=h.groupby("player_id").agg(history_rows=("week","size"),prior_points=("fantasy_points_ppr","sum"))
    b=recent.groupby("player_id").agg(recent_rows=("week","size"),max_recent=("fantasy_points_ppr","max"),recent_points=("fantasy_points_ppr","sum"),opportunity=("opp","sum"))
    c=old.groupby("player_id").opp.sum()
    z=latest[["position","name","team","fantasy_points_ppr"]].rename(columns={"fantasy_points_ppr":"last_points"}).join(a).join(b)
    z=z[z.history_rows.ge(2)&z.recent_rows.ge(1)].copy()
    z["prior_rank"]=z.groupby("position").prior_points.rank(method="min",ascending=False)
    z=z[z.prior_rank.gt(z.position.map(RANK_LIMIT))&z.max_recent.lt(z.position.map(SPIKE))].copy()
    if z.empty:return pd.DataFrame(columns=FEATURES)
    z["quiet"]=z.max_recent.lt(z.position.map(STARTER))
    z["recent_points"]/=2
    z["opportunity"]/=2
    z["opportunity_change"]=z.opportunity-c.reindex(z.index).fillna(0)/2
    # Rank within position within the eligible pool; weights fixed in advance.
    o=pct(z,"opportunity");t=pct(z,"opportunity_change");f=pct(z,"recent_points")
    z["role_growth"]=.65*o+.35*t
    z["production_gap"]=.5*o+.25*t+.25*(o-f)
    # Snap-only historical rows can supplement identified candidates.
    # Never use future snap rows or the future schedule to define the pool.
    ss=s[s.week.ge(week-4)&s.week.lt(week)].copy()
    joined=h.merge(ss,on=["player_id","week","team"],how="left",validate="one_to_one")
    count=joined.groupby("player_id").offense_snaps.count()
    z["snap_history_complete"]=count.reindex(z.index,fill_value=0).eq(z.history_rows)
    new=ss[ss.week.ge(week-2)].groupby("player_id").offense_snaps.sum()
    prev=ss[ss.week.lt(week-2)].groupby("player_id").offense_snaps.sum()
    z["snap_recent"]=new.reindex(z.index).fillna(0)/2
    z["snap_change"]=z.snap_recent-prev.reindex(z.index).fillna(0)/2
    z["snap_role"]=np.nan
    q=z[z.snap_history_complete]
    z.loc[q.index,"snap_role"]=.5*q.role_growth+.3*pct(q,"snap_recent")+.2*pct(q,"snap_change")
    return z.reset_index()[FEATURES]


def outcomes(z,p,week):
    # Only evaluated after features and candidate pool have been constructed.
    q=p[p.week.between(week,week+2)][["player_id","week","fantasy_points_ppr"]].copy()
    z=z.copy()
    x=q.pivot(index="player_id",columns="week",values="fantasy_points_ppr").reindex(columns=range(week,week+3))
    a=x.reindex(z.player_id).to_numpy(float)
    threshold=z.position.map(STARTER).to_numpy()[:,None]
    known=np.isfinite(a)
    hit=(known&(a>=threshold)).sum(axis=1)
    z["observed_games"]=known.sum(axis=1)
    z["recorded_points"]=np.nansum(a,axis=1)
    z["documented_breakout"]=hit>=2
    z["unresolved_possible"]=(hit<2)&(hit+3-known.sum(axis=1)>=2)
    z["first_hit_week"]=np.where((known&(a>=threshold)).any(axis=1),week+np.argmax(known&(a>=threshold),axis=1),np.nan)
    for offset in range(3):z[f"actual_w{offset}"]=a[:,offset]
    return z


def season_weeks(schedule,year):
    g=schedule[schedule.season.eq(year)&schedule.game_type.eq("REG")]
    # Avoid final regular-season week, when many fantasy leagues have finished.
    end=16 if year<=2020 else 17
    complete=g.groupby("week")[["home_score","away_score"]].apply(lambda a:a.notna().all().all())
    for w in range(5,end-1):
        if not all(bool(complete.get(j,False)) for j in range(w-4,w+3)):
            raise ValueError(f"Incomplete relevant NFL week {year} {w}")
        yield w


def select_and_grade(z):
    rows=[];selected=[]
    for pool,eligible,models in [("all",z,MODELS),("quiet",z[z.quiet],MODELS),
                                  ("matched_snaps",z[z.snap_history_complete],(*MODELS,"snap_role"))]:
        for (year,week,pos),g in eligible.groupby(["season","week","position"]):
            if len(g)<TOP_K:continue
            # Deterministic tie-breaking by latest scoring and player ID.
            for m in models:
                q=g.sort_values([m,"player_id"],ascending=[False,True]).head(TOP_K)
                if not np.isfinite(q[m]).all():raise ValueError("Missing ranking feature")
                for r in q.itertuples():
                    selected.append(dict(pool=pool,season=int(year),week=int(week),position=pos,model=m,
                        player_id=r.player_id,name=r.name,team=r.team,score=float(getattr(r,m)),
                        documented_breakout=bool(r.documented_breakout),unresolved_possible=bool(r.unresolved_possible),
                        recorded_points=float(r.recorded_points),observed_games=int(r.observed_games),
                        first_hit_week=None if pd.isna(r.first_hit_week) else int(r.first_hit_week)))
    s=pd.DataFrame(selected)
    for (pool,pos,method),g in s.groupby(["pool","position","model"]):
        for span,h in [("all",g),("2023_25",g[g.season.ge(2023)]),*[(str(y),q) for y,q in g.groupby("season")]]:
            rate=h.documented_breakout.mean()
            by=h.groupby("season").documented_breakout.mean()
            rows.append(dict(pool=pool,position=pos,model=method,span=span,n=len(h),
                hits=int(h.documented_breakout.sum()),hit_rate=float(rate),
                possible_unresolved=int(h.unresolved_possible.sum()),upper_possible_rate=float((h.documented_breakout|h.unresolved_possible).mean()),
                mean_recorded_points=float(h.recorded_points.mean()),all_three_recorded=int(h.observed_games.eq(3).sum()),
                equal_year_hit_rate=float(by.mean()),mean_first_hit_lead=float((h.first_hit_week-h.week+1)[h.documented_breakout].mean())))
    paired=[]
    for (pool,pos,method),g in s.groupby(["pool","position","model"]):
        if method=="recent_points":continue
        a=g.groupby(["season","week"]).agg(hits=("documented_breakout","mean"),points=("recorded_points","mean"))
        b=s[(s.pool==pool)&(s.position==pos)&(s.model=="recent_points")].groupby(["season","week"]).agg(hits=("documented_breakout","mean"),points=("recorded_points","mean"))
        diff=a-b
        if diff.isna().any().any():raise ValueError("Unmatched evaluation weeks")
        by=diff.groupby("season").mean()
        paired.append(dict(pool=pool,position=pos,model=method,weeks=len(diff),
            hit_rate_edge=float(diff.hits.mean()),point_edge=float(diff.points.mean()),
            equal_year_hit_rate_edge=float(by.hits.mean()),positive_seasons=int(by.hits.gt(1e-8).sum()),
            seasons=len(by),by_year={str(y):float(r.hits) for y,r in by.iterrows()}))
    return s,rows,paired


def self_test():
    p=pd.DataFrame([dict(player_id=f"p{i:02}",position="RB",name=f"Player {i}",team="A",week=w,fantasy_points_ppr=float(i%10),carries=float(i%7+w),targets=float(i%3)) for i in range(50) for w in range(1,8)])
    snap=p[["player_id","week","team"]].assign(offense_snaps=20.)
    a=features(p,snap,5)
    assert len(a)>0
    change=p.copy()
    change.loc[change.week.ge(5),["fantasy_points_ppr","carries","targets"]]=9999.
    sn=snap.copy();sn.loc[sn.week.ge(5),"offense_snaps"]=9999.
    pd.testing.assert_frame_equal(a,features(change,sn,5))
    pd.testing.assert_frame_equal(a,features(p[p.week.lt(5)],snap[snap.week.lt(5)],5))
    scored=outcomes(a,p,5)
    assert not scored.documented_breakout.any()
    modified=p.copy()
    modified.loc[modified.week.between(5,6),"fantasy_points_ppr"]=30.
    assert outcomes(a,modified,5).documented_breakout.all()
    missing=outcomes(a,p[p.week.lt(5)],5)
    assert not missing.documented_breakout.any() and missing.unresolved_possible.all()
    print("WAIVER_TEMPORAL_AND_OUTCOME_TESTS_PASS",flush=True)


def clean(value):
    if isinstance(value,dict):return {k:clean(v) for k,v in value.items()}
    if isinstance(value,list):return [clean(v) for v in value]
    if isinstance(value,(float,np.floating)) and not np.isfinite(value):return None
    return value


def main():
    self_test()
    raw=ROOT/"raw";raw.mkdir(parents=True,exist_ok=True)
    receipts={}
    def load(name,relative):
        path=raw/name
        receipts[name]=download(path,relative)
        return pd.read_csv(path,low_memory=False)
    schedule=load("schedule.csv","schedules/games.csv")
    master=load("players_master.csv","players/players.csv")
    frames=[];coverage=[]
    for year in YEARS:
        p=player_rows(load(f"player_{year}.csv",f"stats_player/stats_player_week_{year}.csv"),year)
        s,diag=snap_rows(load(f"snaps_{year}.csv",f"snap_counts/snap_counts_{year}.csv"),master,year)
        for week in season_weeks(schedule,year):
            f=features(p,s,week)
            q=outcomes(f,p,week)
            q.insert(0,"week",week);q.insert(0,"season",year)
            frames.append(q)
        yy=pd.concat([q for q in frames if q.season.iloc[0]==year],ignore_index=True)
        coverage.append(dict(season=year,player_rows=len(p),candidates=len(yy),snap_complete=int(yy.snap_history_complete.sum()),quiet=int(yy.quiet.sum()),**diag))
        print("WAIVER_SEASON",json.dumps(coverage[-1]),flush=True)
    z=pd.concat(frames,ignore_index=True)
    ranked,results,pairs=select_and_grade(z)
    out=clean(dict(experiment="FI-WAIVER-001",status="RETROSPECTIVE_PROXY_NOT_ROSTER_AVAILABILITY",
        seasons=list(YEARS),top_k_per_position=TOP_K,rank_limits=RANK_LIMIT,starter_thresholds=STARTER,spike_thresholds=SPIKE,
        horizon_calendar_weeks=3,coverage=coverage,candidate_rows=len(z),unique_player_seasons=len(z[["season","player_id"]].drop_duplicates()),
        selected_rows=len(ranked),outcome_invariance_passed=True,receipts=receipts,comparisons=results,paired_vs_recent=pairs,
        limitations=["Historical weekly revised data; no verified historical publication cutoffs, real transaction data, roster percentages, or current league availability.",
          "Pool requires at least two of preceding four recorded player-weeks and at least one in latest two; bottom of recent four-week scoring rank outside RB30/WR36/TE12 and no latest-two reported spike >= 15/15/12.",
          "Calendar-window opportunity uses sums of recorded values divided by window length; missing scoring/snap rows are not verified DNP or true zero.",
          "Documented breakout means at least two of next three NFL calendar weeks with recorded points >=12 RB/WR or >=10 TE; no-record outcomes cannot prove failure; possible unresolved upper bound shown.",
          "Top three per position per week, no real transactions, roster or FAAB costs; repeated candidates and overlapping outcomes are not independent.",
          "Matched-snap subset requires every prior scoring row in four-week window has valid snap match; current static master identity crosswalk, not a historical roster snapshot; snap-only players without prior stat rows excluded.",
          "All fixed weights are exploratory and no current-season holdout or market benchmark exists. Do not promote until prospective validation."]))
    z.to_csv(ROOT/"candidate_rows.csv",index=False)
    ranked.to_csv(ROOT/"ranked_picks.csv",index=False)
    (ROOT/"summary.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("WAIVER_RESULTS",json.dumps([x for x in out["comparisons"] if x["span"]=="all" and x["pool"]=="all"]),flush=True)


if __name__=="__main__":main()
