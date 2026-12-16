"""FI-PREGAME-002: frozen multi-season replication; role-specific QB prior.

Earlier seasons without timestamped depth snapshots are reported as blocked,
not silently replaced by week-labelled depth charts. 2026 informed the QB
hypothesis and is explicitly a development season, not independent validation.
"""
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

import pregame_availability_replay as old

SEASONS = range(2022,2027)
MODELS = ("baseline","component","position_adjusted","rank_adjusted",
          "qb_role_adjusted","pooled_qb_role_adjusted")
URL = "https://github.com/nflverse/nflverse-data/releases/download/"


def download(root,name,relative):
    path=root/name
    if not path.exists():
        with urlopen(Request(URL+relative,headers={"User-Agent":"NFL-Edge-FI-research"}),timeout=120) as r:
            path.write_bytes(r.read())
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strict_depth(raw):
    needed={"dt","team","gsis_id","pos_abb","pos_rank"}
    missing=sorted(needed-set(raw.columns))
    if missing:
        return None,{"status":"BLOCKED_SCHEMA","missing":missing,"columns":list(raw.columns)}
    d=raw.copy()
    # Require an explicit offset or Z and a time; no date-only/week-only surrogate.
    explicit=d.dt.astype(str).str.contains(r"T\d{2}:\d{2}.*(?:Z|[+-]\d{2}:?\d{2})$",regex=True)
    d["snapshot_utc"]=pd.to_datetime(d.dt.where(explicit),utc=True,errors="coerce")
    valid=d.snapshot_utc.notna()
    if not valid.any():
        return None,{"status":"BLOCKED_TIMESTAMP","rows":len(d)}
    return d[valid].copy(),{"status":"TIMESTAMP_SCHEMA_OK","rows":len(d),
                           "valid_timestamps":int(valid.sum()),"first":str(d.snapshot_utc.min()),
                           "last":str(d.snapshot_utc.max())}


def load_season(root,season,schedule):
    dp=download(root,f"depth_{season}.csv",f"depth_charts/depth_charts_{season}.csv")
    d,diag=strict_depth(pd.read_csv(dp,low_memory=False))
    diag.update(season=season,depth_sha256=digest(dp))
    if d is None:return None,diag
    pp=download(root,f"players_week_{season}.csv",f"stats_player/stats_player_week_{season}.csv")
    p=pd.read_csv(pp,low_memory=False)
    p=p[p.season_type.eq("REG")&p.season.eq(season)&p.week.le(14)&
        p.position.isin(old.FLOOR)&p.player_id.notna()].copy()
    if p.duplicated(["player_id","week"]).any():
        raise ValueError(f"Duplicate weekly IDs: {season}")
    s=schedule[schedule.season.eq(season)&schedule.game_type.eq("REG")&schedule.week.le(14)]
    if s.empty:raise ValueError(f"No schedule: {season}")
    # Preseason dates can appear in the file; prior 7-day cutoff still enforced.
    z,coverage=old.candidates(d,s,p)
    diag.update(coverage=coverage,player_sha256=digest(pp))
    if z.empty or not z.week.ge(old.START_TEST).any():
        diag["status"]="BLOCKED_NO_MATCHED_EVALUATION"
        return None,diag
    z.insert(0,"season",season)
    diag["status"]="EVALUATED"
    return z,diag


def role_probability(train,pos,rank):
    # Same estimator as V0.6.5 except backups at QB have a weak, structurally
    # lower prior: 1 recorded game in 10 equivalent observations. This fixed
    # hypothesis was proposed AFTER seeing 2026; do not optimize these constants.
    _, standard=old.probabilities(train,pos,rank)
    if pos=="QB" and rank=="rank2plus":
        q=train[train.position.eq(pos)&train.rank_group.eq(rank)]
        return float((q.recorded.sum()+1)/(len(q)+10))
    return standard


def predictions(z):
    z=z.copy()
    for (season,week),g in z.groupby(["season","week"],sort=True):
        local=z[z.season.eq(season)&z.week.lt(week)]
        pooled=z[z.season.lt(season)|(z.season.eq(season)&z.week.lt(week))]
        assert not (pooled.season.gt(season)|(pooled.season.eq(season)&pooled.week.ge(week))).any()
        for (pos,rank),q in g.groupby(["position","rank_group"]):
            pp,pr=old.probabilities(local,pos,rank)
            z.loc[q.index,"position_probability"]=pp
            z.loc[q.index,"rank_probability"]=pr
            z.loc[q.index,"qb_role_probability"]=role_probability(local,pos,rank)
            z.loc[q.index,"pooled_qb_role_probability"]=role_probability(pooled,pos,rank)
            z.loc[q.index,"prior_season_rows"]=int(pooled.season.lt(season).sum())
    for col in ("position","rank","qb_role","pooled_qb_role"):
        z[col+"_adjusted"]=z.component*z[col+"_probability"]
    return z


def win(x):
    return (x>1e-8).astype(float)+.5*(abs(x)<=1e-8)


def compare_lineups(z,decision):
    records=[]
    for (season,week),g in z.groupby(["season","week"]):
        g=g.reset_index(drop=True)
        groups={pos:g.index[g.position.eq(pos)].to_numpy() for pos in old.FLOOR}
        rec=np.r_[groups["WR"],groups["TE"]]; flex=np.r_[groups["RB"],rec]
        if len(groups["QB"])<3 or len(groups["RB"])<4 or len(rec)<4:continue
        seed=[6301,int(week)] if decision=="flex" else [6302,int(week)]
        rng=np.random.default_rng(seed)
        a=g.actual.to_numpy();base=g.baseline.to_numpy()
        for trial in range(300):
            q=rng.choice(groups["QB"],2 if decision=="flex" else 3,replace=False)
            rb=rng.choice(groups["RB"],4,replace=False)
            wr=rng.choice(rec,4,replace=False)
            f=np.setdiff1d(flex,np.r_[rb,wr])
            if len(f)<3:continue
            f=rng.choice(f,3 if decision=="flex" else 2,replace=False)
            if decision=="flex":
                own=np.r_[q[0],rb[:2],wr[:2]];opp=np.r_[q[1],rb[2:],wr[2:],f[2]]
                cand=f[:2]
            else:
                own=np.r_[rb[:2],wr[:2],f[0]];opp=np.r_[q[2],rb[2:],wr[2:],f[1]]
                cand=q[:2]
            assert len(set(np.r_[own,opp,cand]))==13
            if abs(base[cand[0]]-base[cand[1]])>5:continue
            obs=a[own].sum()-a[opp].sum()+a[cand]
            w=win(obs);b=int(np.argmax(base[cand]))
            for model in MODELS:
                pick=int(np.argmax(g[model].to_numpy()[cand]))
                records.append(dict(season=int(season),week=int(week),trial=trial,decision=decision,
                    model=model,win=float(w[pick]),net=float(w[pick]-w[b]),changed=int(pick!=b),
                    no_record_pick=int(g.recorded.iloc[cand[pick]]==0),
                    points_delta=float(obs[pick]-obs[b])))
    return pd.DataFrame(records)


def summary(z):
    results=[]
    for model in MODELS:
        e=z[model]-z.actual
        r=z[z.recorded.eq(1)]
        results.append(dict(model=model,n=len(z),mae=float(e.abs().mean()),
                            recorded_mae=float((r[model]-r.actual).abs().mean()) if len(r) else None))
    return results


def calibration(z):
    result=[]
    for (pos,rank),g in z.groupby(["position","rank_group"]):
        for m in ("position","rank","qb_role","pooled_qb_role"):
            p=g[m+"_probability"]
            result.append(dict(position=pos,rank_group=rank,model=m,n=len(g),recorded=int(g.recorded.sum()),
                               observed=float(g.recorded.mean()),predicted=float(p.mean()),
                               brier=float(((p-g.recorded)**2).mean())))
    return result


def decision_summary(z):
    if z.empty:return []
    rows=[]
    for (decision,m),g in z.groupby(["decision","model"]):
        weekly=g.groupby(["season","week"]).net.agg(["sum","size"])
        rng=np.random.default_rng(6303)
        idx=rng.integers(0,len(weekly),size=(2000,len(weekly)))
        interval=np.quantile(weekly["sum"].to_numpy()[idx].sum(axis=1)/weekly["size"].to_numpy()[idx].sum(axis=1),[.025,.975])
        rows.append(dict(decision=decision,model=m,n=len(g),wins=float(g.win.sum()),
                        net_wins=float(g.net.sum()),win_rate=float(g.win.mean()),
                        changed=int(g.changed.sum()),no_record_picks=int(g.no_record_pick.sum()),
                        points_delta=float(g.points_delta.mean()),weekly_delta_interval=interval.tolist()))
    return rows


def run(root=Path("fi_pregame_replication")):
    raw=root/"raw";raw.mkdir(parents=True,exist_ok=True)
    schedule_path=download(raw,"schedule.csv","schedules/games.csv")
    schedule=pd.read_csv(schedule_path,low_memory=False)
    frames=[];audit=[]
    for season in SEASONS:
        try:
            z,diag=load_season(raw,season,schedule)
        except Exception as e:
            diag=dict(season=season,status="ERROR",error=str(e));z=None
        audit.append(diag)
        print("SEASON_AUDIT",json.dumps({k:v for k,v in diag.items() if k!="coverage"}),flush=True)
        if z is not None:frames.append(z)
    if not frames:
        (root/"report.json").write_text(json.dumps({"audit":audit},indent=2))
        raise ValueError("No eligible historical seasons")
    z=predictions(pd.concat(frames,ignore_index=True))
    test=z[z.week.ge(old.START_TEST)].copy()
    d=pd.concat([compare_lineups(test,"flex"),compare_lineups(test,"QB")],ignore_index=True)
    reports=[]
    for season,g in test.groupby("season"):
        reports.append(dict(season=int(season),n=len(g),no_record=int((1-g.recorded).sum()),
                            results=summary(g),calibration=calibration(g),
                            decisions=decision_summary(d[d.season.eq(season)])))
    report=dict(experiment="FI-PREGAME-002",version="0.6.6",audit=audit,results=reports,
                pooled=summary(test),pooled_calibration=calibration(test),pooled_decisions=decision_summary(d),
                schedule_sha256=digest(schedule_path),
                limitations=["retrospective; 2026 inspired the QB hypothesis, not independent validation",
                    "date-only and week-labelled depth charts blocked; explicit timestamps not independently certified",
                    "zero recorded score proxy for missing rows, not confirmed DNP or league zero",
                    "earlier-season pooling only; within-season weeks strictly prior",
                    "fixed QB backup prior 1/10, not optimized against these seasons",
                    "rank1 means best depth-chart position slot, not unique WR ordering",
                    "one flex or QB choice; overlapping synthetic rosters; no external projections",
                    "weekly bootstrap descriptive; few seasons and reused historical data"])
    z.to_csv(root/"candidates.csv",index=False)
    d.to_csv(root/"decisions.csv",index=False)
    (root/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("PREGAME_REPLICATION_REPORT",json.dumps(report,allow_nan=False),flush=True)
    # Claim success only when development-season replay completes; blocked older
    # schemas are explicit findings, unexpected errors fail the research job.
    if any(a["status"]=="ERROR" for a in audit) or not any(a["season"]==2026 and a["status"]=="EVALUATED" for a in audit):
        raise SystemExit(1)


if __name__=="__main__":
    run()
