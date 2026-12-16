"""FI-PREGAME-001: depth-snapshot candidate universe and availability adjustment.

Research-only. Outcome = published PPR when a player-week is recorded, else
zero *recorded* points in a completed week. Missing rows are not proof of DNP,
nor guaranteed league-scoring zeros. Injury reports are deliberately excluded.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

FLOOR = {"QB":12, "RB":7, "WR":7, "TE":5}
MODELS = ("baseline", "component", "position_adjusted", "rank_adjusted")
START_TEST = 8


def project(h, pos):
    """Fixed 50:50 component blend from FI-LINEUP-002; only earlier weeks."""
    recent=h.tail(8)
    w=.82**np.arange(len(recent)-1,-1,-1)
    c=np.average(recent.carries,weights=w)
    ca=h.carries.sum()
    fum=2*h.fumbles_lost_total.mean()
    if pos=="QB":
        b=np.average(recent.fantasy_points_ppr,weights=w)
        a=np.average(recent.attempts,weights=w)
        at=h.attempts.sum()
        yp=(h.passing_yards.sum()+700)/(at+100)
        td=(h.passing_tds.sum()+4.5)/(at+100)
        it=(h.passing_interceptions.sum()+2.5)/(at+100)
        yr=(h.rushing_yards.sum()+80)/(ca+20)
        rt=(h.rushing_tds.sum()+.7)/(ca+20)
        v=a*(yp/25+4*td-2*it)+c*(yr/10+6*rt)-fum
    else:
        b=(recent if pos=="TE" else h).fantasy_points_ppr.mean()
        t=np.average(recent.targets,weights=w)
        ta=h.targets.sum()
        yp=(h.rushing_yards.sum()+120)/(ca+30)
        rt=(h.rushing_tds.sum()+.9)/(ca+30)
        catch=(h.receptions.sum()+30*{"RB":.75,"WR":.65,"TE":.70}[pos])/(ta+30)
        yr=(h.receiving_yards.sum()+30*{"RB":5.5,"WR":8,"TE":7}[pos])/(ta+30)
        td=(h.receiving_tds.sum()+1.35)/(ta+30)
        v=c*(yp/10+6*rt)+t*(catch+yr/10+6*td)-fum
    if not np.isfinite([b,v]).all():
        raise ValueError("Nonfinite projection")
    return float(b),float((b+v)/2)


def candidates(depth,schedule,players):
    d=depth[depth.pos_abb.isin(FLOOR)].copy()
    d["snapshot_utc"]=pd.to_datetime(d.snapshot_utc,utc=True,errors="raise")
    d["pos_rank"]=pd.to_numeric(d.pos_rank,errors="coerce")
    p=players.sort_values(["player_id","week"])
    if p.duplicated(["player_id","week"]).any():
        raise ValueError("Duplicate scoring keys")
    histories={pid:g for pid,g in p.groupby("player_id")}
    outcomes=p.set_index(["week","player_id"])
    rows=[]; coverage=[]
    for week,g in schedule.groupby("week"):
        if g[["home_score","away_score"]].isna().any().any():
            continue  # completed-week research only
        first=pd.to_datetime(g.gameday).min()
        day=first-pd.Timedelta(days=(first.weekday()-1)%7)
        cutoff=(day+pd.Timedelta(hours=12)).tz_localize("America/New_York").tz_convert("UTC")
        if cutoff>=first.tz_localize("America/New_York").tz_convert("UTC"):
            raise ValueError("Cutoff not before first game day")
        teams=sorted(set(g.home_team)|set(g.away_team))
        current=[]; missing=[]; incomplete=[]; valid_snapshots=[]
        for team in teams:
            a=d[d.team.eq(team)&d.snapshot_utc.lt(cutoff)&
                d.snapshot_utc.ge(cutoff-pd.Timedelta(days=7))]
            if a.empty:
                missing.append(team);continue
            snap=a.snapshot_utc.max()
            q=a[a.snapshot_utc.eq(snap)]
            if set(q.pos_abb)!=set(FLOOR):
                incomplete.append(team);continue
            valid_snapshots.append(team)
            q=q[q.gsis_id.notna()&q.pos_rank.notna()&q.pos_rank.ge(1)]
            for (pid,pos),rank in q.groupby(["gsis_id","pos_abb"]).pos_rank.min().items():
                current.append(dict(week=int(week),pid=pid,team=team,position=pos,rank=int(rank),
                                    snapshot=str(snap),cutoff=str(cutoff)))
        q=pd.DataFrame(current)
        if q.empty:
            coverage.append(dict(week=int(week),scheduled_teams=len(teams),valid_teams=0,
                                 missing_teams=missing,incomplete_teams=incomplete,eligible=0))
            continue
        amb=q[q.duplicated("pid",False)]
        q=q[~q.pid.isin(amb.pid)]
        eligible=[]
        for r in q.to_dict("records"):
            h=histories.get(r["pid"])
            if h is None:continue
            h=h[h.week.lt(week)]
            if len(h)<3:continue
            assert h.week.max()<week
            b,v=project(h,r["position"])
            if b<FLOOR[r["position"]]:continue
            r.update(baseline=b,component=v,prior_games=len(h),
                     rank_group="rank1" if r["rank"]==1 else "rank2plus")
            key=(week,r["pid"])
            observed=key in outcomes.index
            a=outcomes.loc[key] if observed else None
            if observed and not np.isfinite(a.fantasy_points_ppr):
                raise ValueError("Nonfinite published target")
            # The current outcome is only attached AFTER pregame selection and prediction.
            r.update(recorded=int(observed),actual=float(a.fantasy_points_ppr) if observed else 0.,
                     team_mismatch=bool(observed and a.team!=r["team"]))
            eligible.append(r)
        rows.extend(eligible)
        # Coverage against observed-game eligible players (diagnostic only, not features).
        reference=[]
        for r in p[p.week.eq(week)].itertuples():
            h=histories[r.player_id]
            h=h[h.week.lt(week)]
            if len(h)>=3 and project(h,r.position)[0]>=FLOOR[r.position]:
                reference.append(r.player_id)
        pool={r["pid"] for r in eligible}
        coverage.append(dict(week=int(week),scheduled_teams=len(teams),valid_teams=len(valid_snapshots),
                             missing_teams=missing,incomplete_teams=incomplete,ambiguous_ids=int(amb.pid.nunique()),
                             eligible=len(eligible),recorded=sum(r["recorded"] for r in eligible),
                             observed_reference=len(reference),reference_captured=len(set(reference)&pool),
                             team_mismatches=sum(r["team_mismatch"] for r in eligible)))
    return pd.DataFrame(rows),coverage


def probabilities(train, pos, rank):
    p=train[train.position.eq(pos)]
    # Fixed regularization; no tuning against evaluation weeks.
    position=(p.recorded.sum()+9)/(len(p)+10)
    q=p[p.rank_group.eq(rank)]
    grouped=(q.recorded.sum()+20*position)/(len(q)+20)
    return float(position),float(grouped)


def score_predictions(z):
    z=z.copy()
    for week,g in z.groupby("week"):
        train=z[z.week.lt(week)]
        for (pos,rank),group in g.groupby(["position","rank_group"]):
            pp,pr=probabilities(train,pos,rank)
            z.loc[group.index,"position_probability"]=pp
            z.loc[group.index,"rank_probability"]=pr
            z.loc[group.index,"training_rows"]=len(train)
    z["position_adjusted"]=z.component*z.position_probability
    z["rank_adjusted"]=z.component*z.rank_probability
    return z


def stats(test):
    results=[]
    for pos,g in [("ALL",test),*list(test.groupby("position"))]:
        for model in MODELS:
            err=g[model]-g.actual
            observed=g[g.recorded.eq(1)]
            results.append(dict(position=pos,model=model,n=len(g),mae=float(err.abs().mean()),
                                rmse=float(np.sqrt((err**2).mean())),bias=float(err.mean()),
                                recorded_only_mae=float((observed[model]-observed.actual).abs().mean())))
    return results


def lineup(test):
    rows=[]
    for week,g in test.groupby("week"):
        g=g.reset_index(drop=True)
        groups={pos:g.index[g.position.eq(pos)].to_numpy() for pos in FLOOR}
        rec=np.r_[groups["WR"],groups["TE"]]; flex=np.r_[groups["RB"],rec]
        if len(groups["QB"])<2 or len(groups["RB"])<4 or len(rec)<4:continue
        rng=np.random.default_rng([6301,int(week)])
        actual=g.actual.to_numpy();base=g.baseline.to_numpy()
        for trial in range(300):
            q=rng.choice(groups["QB"],2,replace=False)
            rb=rng.choice(groups["RB"],4,replace=False)
            wr=rng.choice(rec,4,replace=False)
            pool=np.setdiff1d(flex,np.r_[rb,wr])
            if len(pool)<3:continue
            f=rng.choice(pool,3,replace=False)
            own=np.r_[q[0],rb[:2],wr[:2]];opp=np.r_[q[1],rb[2:],wr[2:],f[2]]
            cand=f[:2]
            if abs(base[cand[0]]-base[cand[1]])>5:continue
            assert len(set(np.r_[own,opp,cand]))==13
            obs=actual[own].sum()-actual[opp].sum()+actual[cand]
            wins=(obs>1e-8)+.5*(np.abs(obs)<=1e-8)
            baseline=int(np.argmax(base[cand]))
            for model in MODELS:
                pick=int(np.argmax(g[model].to_numpy()[cand]))
                rows.append(dict(week=int(week),trial=trial,model=model,win=float(wins[pick]),
                                 net=float(wins[pick]-wins[baseline]),changed=int(pick!=baseline),
                                 no_record_pick=int(g.recorded.iloc[cand[pick]]==0),
                                 points_delta=float(obs[pick]-obs[baseline])))
    z=pd.DataFrame(rows)
    results=[]
    for model,g in z.groupby("model"):
        results.append(dict(model=model,n=len(g),wins=float(g.win.sum()),net_wins=float(g.net.sum()),
                            win_rate=float(g.win.mean()),changed=int(g.changed.sum()),
                            no_record_picks=int(g.no_record_pick.sum()),points_delta=float(g.points_delta.mean())))
    return results,z


def run(root=Path("fi_audit")):
    p=pd.read_parquet(root/"normalized/players.parquet")
    d=pd.read_parquet(root/"normalized/depth.parquet")
    s=pd.read_csv(root/"raw/schedule_2026.csv",low_memory=False)
    s=s[s.season.eq(2026)&s.game_type.eq("REG")&s.week.le(14)]
    z,coverage=candidates(d,s,p)
    z=score_predictions(z)
    test=z[z.week.ge(START_TEST)]
    if test.empty:raise ValueError("No eligible evaluation candidates")
    results=stats(test)
    decisions,decision_rows=lineup(test)
    brier={m:float(((test[m]-test.recorded)**2).mean()) for m in ["position_probability","rank_probability"]}
    counts=[]
    for (pos,rank),g in test.groupby(["position","rank_group"]):
        counts.append(dict(position=pos,rank_group=rank,n=len(g),recorded=int(g.recorded.sum()),
                           recorded_rate=float(g.recorded.mean()),predicted_rate=float(g.rank_probability.mean())))
    hashes={f:hashlib.sha256((root/"raw"/f).read_bytes()).hexdigest() for f in
            ["players_week_2026.csv","depth_2026.csv","schedule_2026.csv"]}
    report=dict(experiment="FI-PREGAME-001",version="0.6.5",test_weeks=sorted(test.week.unique().tolist()),
                test_candidates=len(test),test_missing_score_rows=int((1-test.recorded).sum()),
                coverage=coverage,recorded_rate_by_rank=counts,record_brier=brier,
                prediction_results=results,lineup_results=decisions,raw_sha256=hashes,
                limitations=["2026 only; retrospective, previously examined season",
                  "candidate universe from latest depth snapshot before Tuesday noon Eastern; snapshot history not independently certified",
                  "missing published player-week row = zero recorded points proxy, not verified DNP or league score",
                  "no timestamped injury or practice reports used; no late-week lineup changes",
                  "minimum three prior recorded appearances and fixed position scoring floors",
                  "rank is best position-slot rank; WR ranks do not represent unique ordinal team WR order",
                  "earlier-week updated data could include later corrections",
                  "synthetic overlapping matchups; six offensive starters; one flex decision",
                  "no ESPN or sportsbook benchmark"])
    out=root/"normalized"
    z.to_csv(out/"pregame_availability_candidates.csv",index=False)
    decision_rows.to_csv(out/"pregame_availability_decisions.csv",index=False)
    (out/"pregame_availability_report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("PREGAME_AVAILABILITY_REPORT",json.dumps(report,allow_nan=False))


if __name__=="__main__":
    run()
