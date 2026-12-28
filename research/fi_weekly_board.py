"""FI-PRODUCT-001: shared weekly player outlook research snapshot.
Use pre-week information only. Conditional on a recorded scoring row, not health.
Evaluate 2021–24 development seasons; export a single historical demo board.
"""
import json, hashlib
from pathlib import Path
import pandas as pd
import numpy as np
import fi_draft_decisions as d
import fi_season_replay as s
import fi_season_acquisition as aq
import fi_season_continuity_v2 as v2
import fi_season_availability as a
from fi_draft_baseline import clean
from collections import defaultdict

OUT=Path("fi_weekly_board")
POS=("QB","RB","WR","TE")
YEARS=range(2018,2025)
EVAL=range(2021,2025)
WEEKS=range(3,15)
MODELS=("recent","role","matchup")
DEMO=(2024,12)
SHRINK=40.
LOW={"QB":12.,"RB":8.,"WR":8.,"TE":6.}
BOOM={"QB":25.,"RB":20.,"WR":20.,"TE":15.}

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def schedule_for(y,schedule):
    game,_=v2.kickoff_index(schedule,y)
    map_={}
    for r in schedule[schedule.season.eq(y)&schedule.game_type.eq("REG")&schedule.week.le(14)].itertuples():
        w=int(r.week);home=a.team(r.home_team);away=a.team(r.away_team)
        map_[w,home]=away;map_[w,away]=home
    assert set(game)==set(map_)
    return game,map_

def make_features(y,board,raw,schedule):
    game,opponents=schedule_for(y,schedule)
    # Board labels from historical ADP; no mutable ADP team fields read.
    names={s.key_for(r):str(r.name) for r in board.itertuples()}
    groups={s.key_for(r):r.position for r in board.itertuples()}
    prior={s.key_for(r):float(r.blend)/17 for r in board.itertuples()}
    adp={s.key_for(r):float(r.adp) for r in board.itertuples()}
    hist=defaultdict(list);usage=defaultdict(list);clubhist=defaultdict(list)
    defense=defaultdict(list);league=defaultdict(list)
    rows=[]
    for w in range(1,15):
        if w>=3:
            first=min(t for (wk,_),t in game.items() if wk==w)
            cutoff=aq.waiver_cutoff(first)
            previous=max(t for (wk,_),t in game.items() if wk==w-1)
            if previous+pd.Timedelta(hours=6)<=cutoff:
                base=s.forecasts(prior,groups,hist,w)
                role=aq.acquisition_values(base,groups,usage)
                for p,pos in groups.items():
                    h=hist.get(p,[]);prev=clubhist.get(p,[])
                    last=h[-1][0] if h else 0
                    team=prev[-1][1] if prev else None
                    fresh=bool(team and (last==w-1 or (last==w-2 and (w-1,team) not in game)))
                    opp=opponents.get((w,team)) if fresh else None
                    status="scheduled_proxy" if opp else "bye_proxy" if fresh else "needs_verification"
                    # Use only previous completed weeks' recorded position totals.
                    past=defense.get((opp,pos),[]);avg=league.get(pos,[])
                    diff=(sum(past)-len(past)*np.mean(avg))/(len(past)+4) if past and avg else 0.
                    adjust=float(np.clip(.15*diff,-3.,3.))
                    recent=max(0.,float(base[p]));r=max(0.,float(role[p]))
                    rolev=aq.projected_opportunity(usage.get(p,[]),pos)
                    rows.append(dict(season=y,week=w,cutoff=cutoff.isoformat(),pid=p,name=names[p],position=pos,
                        adp=adp.get(p,np.nan),team=team or "",opponent=opp or "",status=status,
                        last_record=last,records=len(h),recent_ppr=float(np.mean([v for _,v in h[-4:]])) if h else np.nan,
                        opportunity=rolev if rolev is not None else np.nan,defense_delta=diff,
                        recent=recent,role=r,matchup=max(0.,r+adjust)))
        # Only after the week's board has been created, expose that week's records.
        q=raw[raw.week.eq(w)]
        # No current-week injury, depth, actual weather, realized statistics or final roster.
        for r in q.itertuples():
            p=str(r.player_id);pos=r.position
            if pos not in POS:continue
            t=a.team(r.team)
            if p not in groups:
                groups[p]=pos;names[p]=str(r.player_display_name)
            if groups[p]!=pos:continue
            hist[p].append((w,float(r.fantasy_points_ppr)))
            usage[p].append((w,float(r.attempts),float(r.carries),float(r.targets)))
            clubhist[p].append((w,t))
        # Record per-team positional totals including zero if no scoring row for that
        # position, only for defense context, not individual outcomes.
        totals=q.assign(defense=q.opponent_team.map(a.team)).groupby(["defense","position"]).fantasy_points_ppr.sum()
        for (wk,t),opp in opponents.items():
            if wk!=w:continue
            for pos in POS:
                v=float(totals.get((t,pos),0.))
                defense[t,pos].append(v);league[pos].append(v)
    return pd.DataFrame(rows)

def actuals(raw,y):
    q=raw[["week","player_id","fantasy_points_ppr"]].rename(columns={"player_id":"pid","fantasy_points_ppr":"actual"})
    q=q.assign(season=y,pid=q.pid.astype(str))
    assert not q.duplicated(["season","week","pid"]).any()
    return q

def residuals(train,model,point,pos):
    # Same model errors from prior seasons, conditioning on 5-point forecast band
    # and shrinking toward pooled position errors. No current outcomes in forecast.
    t=train[train.position.eq(pos)]
    assert len(t)>=40,(model,pos,len(t))
    r=t.actual.to_numpy(float)-t[model].to_numpy(float)
    near=(np.floor(t[model].to_numpy(float)/5)==np.floor(point/5))
    n=int(near.sum());alpha=n/(n+SHRINK)
    w=np.full(len(r),(1-alpha)/len(r))
    if n:w[near]+=alpha/n
    v=point+r  # retain possible negative fantasy points
    ix=np.argsort(v,kind="stable")
    return v[ix],w[ix],len(t),n

def quantile(v,w,p):return float(v[min(np.searchsorted(np.round(np.cumsum(w),12),p,side="left"),len(v)-1)])

def score_panel(panel):
    output=[]
    for y in EVAL:
        train=panel[panel.season.lt(y)&panel.actual.notna()&panel.status.eq("scheduled_proxy")&panel.records.ge(2)]
        q=panel[panel.season.eq(y)].copy()
        assert train.season.max()<y
        for model in MODELS:
            rows=[];cache={}
            for r in q.itertuples():
                # Unverified team or sparse history stays explicitly unranked.
                if r.status!="scheduled_proxy" or r.records<2:
                    rows.append(dict(mean=np.nan,p20=np.nan,p80=np.nan,p90=np.nan,p_low=np.nan,p_boom=np.nan,p30=np.nan,p40=np.nan,residual_n=0,band_n=0))
                    continue
                point=getattr(r,model)
                key=(r.position,int(np.floor(point/5)))
                if key not in cache:
                    anchor=key[1]*5.+2.5
                    err,w,n,k=residuals(train,model,anchor,r.position)
                    cache[key]=(err-anchor,w,n,k)
                err,w,n,k=cache[key];v=np.round(err+point,10)
                rows.append(dict(mean=float(w@v),p20=quantile(v,w,.2),p80=quantile(v,w,.8),p90=quantile(v,w,.9),
                    p_low=float(w[v<LOW[r.position]].sum()),p_boom=float(w[v>=BOOM[r.position]].sum()),p30=float(w[v>=30].sum()),p40=float(w[v>=40].sum()),
                    residual_n=n,band_n=k))
            x=pd.concat([q.reset_index(drop=True),pd.DataFrame(rows)],axis=1);x["model"]=model
            output.append(x)
        print("WEEKLY_YEAR",y,len(q),flush=True)
    return pd.concat(output,ignore_index=True)

def summarize(pred):
    out=[];qb=[]
    for (model,pos),g in pred.groupby(["model","position"]):
        q=g[g["mean"].notna()&g.actual.notna()]
        ranked=g[g["mean"].notna()]
        counts=dict(name=model,pos=pos,universe=len(g),ranked=len(ranked),resolved=len(q),
            mae=float((q["mean"]-q.actual).abs().mean()),raw_mae=float((q[model]-q.actual).abs().mean()),
            low_brier=float(((q.p_low-q.actual.lt(LOW[pos]))**2).mean()),
            boom_brier=float(((q.p_boom-q.actual.ge(BOOM[pos]))**2).mean()),
            low_observed=float(q.actual.lt(LOW[pos]).mean()),low_predicted=float(q.p_low.mean()),
            interval60=float(((q.actual>=q.p20)&(q.actual<=q.p80)).mean()))
        out.append(counts)
        if pos=="QB":
            top=ranked.sort_values(["season","week","mean","pid"],ascending=[True,True,False,True]).groupby(["season","week"]).head(12)
            t=top[top.actual.notna()]
            risk=t[t.p_low>=.25]
            other=t[t.p_low<.25]
            qb.append(dict(model=model,top12_slots=len(top),resolved=len(t),low=int(t.actual.lt(LOW[pos]).sum()),
                risk_slots=len(risk),risk_low=int(risk.actual.lt(LOW[pos]).sum()),nonrisk_slots=len(other),nonrisk_low=int(other.actual.lt(LOW[pos]).sum())))
    return clean(dict(metrics=out,qb=qb))

def demo_board(pred):
    # Select the established recent baseline; role and matchup as clearly labeled exploratory comparison.
    y,w=DEMO
    g=pred[pred.season.eq(y)&pred.week.eq(w)&pred.model.eq("recent")].copy()
    # No target-week grades in exported artifact or interface.
    cols=["season","week","cutoff","pid","name","position","adp","team","opponent","status","last_record","records","recent_ppr","opportunity","defense_delta",
          "recent","role","matchup","mean","p20","p80","p90","p_low","p_boom","p30","p40","residual_n","band_n"]
    q=g[cols].rename(columns={"mean":"raw_conditional_mean"}).copy()
    # Remove raw probabilities from product snapshot: calibration is research only.
    # Use percentile range and conditional projection as historical estimates.
    q=q.drop(columns=["p_low","p_boom","p30","p40","raw_conditional_mean","recent"])
    # Use established fixed recent baseline for display; no residual-mean correction promoted.
    q["projection"]=g.recent
    not_ranked=g["mean"].isna()
    q.loc[not_ranked,["projection","p20","p80","p90","role","matchup"]]=np.nan
    for col in q.select_dtypes(include=["float"]).columns:
        q[col]=q[col].round(5)
        q.loc[q[col].eq(0),col]=0.
    return q.sort_values(["position","projection","pid"],ascending=[True,False,True])

def main():
    z=d.verified_inputs()
    sm=json.loads((d.OLD/"summary.json").read_text());sp=d.OLD/"schedule.csv"
    assert digest(sp)==sm["receipts"]["schedule.csv"]["sha256"]
    schedule=pd.read_csv(sp,low_memory=False)
    feats=[];labels=[]
    for y in YEARS:
        raw=s.load_weeks(y).sort_values(["week","player_id"])
        f=make_features(y,z[z.season.eq(y)],raw,schedule)
        # Mutate a target week's outcomes and later records; that week's board must remain identical.
        if y==2024:
            mut=raw.copy();mask=mut.week.ge(DEMO[1])
            mut.loc[mask,["fantasy_points_ppr","attempts","carries","targets"]]=999.
            ff=make_features(y,z[z.season.eq(y)],mut,schedule)
            pd.testing.assert_frame_equal(f[f.week.le(DEMO[1])].reset_index(drop=True),ff[ff.week.le(DEMO[1])].reset_index(drop=True))
        feats.append(f);labels.append(actuals(raw,y))
    panel=pd.concat(feats,ignore_index=True).merge(pd.concat(labels,ignore_index=True),on=["season","week","pid"],how="left",validate="one_to_one")
    pred=score_panel(panel)
    # Probability forecast for all 2024 weeks must be invariant to perturbing 2024 actuals.
    fake=panel.copy();fake.loc[fake.season.eq(2024),"actual"]=1234.
    p2=score_panel(fake)
    c=[x for x in pred.columns if x!="actual"]
    pd.testing.assert_frame_equal(pred[pred.season.eq(2024)][c].reset_index(drop=True),p2[p2.season.eq(2024)][c].reset_index(drop=True))
    OUT.mkdir(exist_ok=True)
    b=demo_board(pred)
    assert not b.pid.duplicated().any() and not any("actual" in x for x in b)
    b.to_csv(OUT/"weekly-demo-2024-w12.csv",index=False,float_format="%.5f")
    pred.to_csv(OUT/"weekly_replay.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    summary=clean(dict(experiment="FI-PRODUCT-001",status="HISTORICAL_RESEARCH_NOT_LIVE",
        evaluation=list(EVAL),windows=list(WEEKS),source_schedule_sha256=digest(sp),mutation_checks=True,**summarize(pred),
        demo=dict(season=DEMO[0],week=DEMO[1],cutoff=b.cutoff.iloc[0],players=len(b),ranked=int(b.projection.notna().sum()),
          by_position=b.groupby("position").projection.count().to_dict(),status_counts=b.status.value_counts().to_dict(),
          file_sha256=digest(OUT/"weekly-demo-2024-w12.csv")),
        limitations=["Reused development seasons; not independent validation. Weekly universe known preseason ADP names and earlier recorded players only, not all NFL active rosters.",
          "Team/opponent and bye are previous-stat-record proxies, not verified current roster/status; stale players and fewer-than-two-record players not ranked.",
          "Outcome grade requires a recorded scoring row. Distribution is conditional on record, no estimate of availability, not medical risk. Missing outcomes never zero-filled.",
          "Historic kickoff schedule is retrospective; pre-week cutoff requires previous kickoff plus 6h; no actual news or contemporaneous ESPN weekly projections.",
          "Fixed role and matchup weights are research candidates; matchup is prior position total allowed vs league with 4-game shrinkage; no causal attribution.",
          "Prototype export uses established recent baseline; conditional historical percentile range and alternate forecasts for exploration only. No live recommendations or probabilities published."]))
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    print("WEEKLY_BOARD_RESULTS",json.dumps(summary),flush=True)
if __name__=="__main__":main()
