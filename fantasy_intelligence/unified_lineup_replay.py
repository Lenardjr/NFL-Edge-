"""FI-LINEUP-002: matched synthetic lineups with component forecasts and dependence.

Each test season uses previous seasons only for error pools and correlations.
Roster sampling is independent of simulation draws. Current-game participants
and teams are observed retrospectively, so this is NOT a live pregame test.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

FLOOR = {"QB": 12, "RB": 7, "WR": 7, "TE": 5}
DRAWS = 2048
BANDS = [-np.inf, 5, 10, 15, 20, np.inf]
MODELS = ("baseline_mean", "baseline_independent", "component_mean",
          "component_independent", "component_correlated")


def forecasts(root):
    rows, hashes = [], {}
    for season in range(2022, 2027):
        path = root / "raw" / (f"replication_{season}.csv" if season < 2026 else "players_week_2026.csv")
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        p = pd.read_csv(path, low_memory=False)
        p = p[p.season_type.eq("REG") & p.week.le(14) &
              p.position.isin(FLOOR) & p.player_id.notna()].sort_values(["player_id", "week"])
        if p.duplicated(["player_id", "week"]).any():
            raise ValueError("Duplicate player-week")
        for pid, g in p.groupby("player_id"):
            for k in range(3, len(g)):
                h, r = g.iloc[:k], g.iloc[k]
                assert h.week.max() < r.week
                pos = r.position
                recent = h.tail(8)
                w = .82 ** np.arange(len(recent)-1, -1, -1)
                c = np.average(recent.carries, weights=w)
                ca = h.carries.sum()
                fum = 2 * h.fumbles_lost_total.mean()
                if pos == "QB":
                    base = np.average(recent.fantasy_points_ppr, weights=w)
                    a = np.average(recent.attempts, weights=w)
                    at = h.attempts.sum()
                    yp = (h.passing_yards.sum()+700)/(at+100)
                    td = (h.passing_tds.sum()+4.5)/(at+100)
                    it = (h.passing_interceptions.sum()+2.5)/(at+100)
                    yr = (h.rushing_yards.sum()+80)/(ca+20)
                    rt = (h.rushing_tds.sum()+.7)/(ca+20)
                    comp = a*(yp/25+4*td-2*it)+c*(yr/10+6*rt)-fum
                else:
                    base = (recent if pos == "TE" else h).fantasy_points_ppr.mean()
                    t = np.average(recent.targets, weights=w)
                    ta = h.targets.sum()
                    yp = (h.rushing_yards.sum()+120)/(ca+30)
                    rt = (h.rushing_tds.sum()+.9)/(ca+30)
                    catch = (h.receptions.sum()+30*{"RB":.75,"WR":.65,"TE":.70}[pos])/(ta+30)
                    yr = (h.receiving_yards.sum()+30*{"RB":5.5,"WR":8,"TE":7}[pos])/(ta+30)
                    td = (h.receiving_tds.sum()+1.35)/(ta+30)
                    comp = c*(yp/10+6*rt)+t*(catch+yr/10+6*td)-fum
                # Fixed 50/50 blend, deliberately not optimized on test years.
                blend = .5 * (base + comp)
                rows.append(dict(season=season, week=int(r.week), pid=pid, position=pos,
                                 team=r.team, game="-".join(sorted([str(r.team), str(r.opponent_team)])),
                                 actual=r.fantasy_points_ppr, base=base, component=blend))
    z = pd.DataFrame(rows)
    if not np.isfinite(z[["actual","base","component"]]).all().all():
        raise ValueError("Nonfinite forecast or target")
    for model in ("base", "component"):
        z[model+"_error"] = z.actual-z[model]
        z[model+"_band"] = pd.cut(z[model], BANDS, labels=False, include_lowest=True)
    return z, hashes


def relationship(a, b):
    return ("teammates" if a.team == b.team else "opponents",
            *sorted((a.position, b.position)))


def correlation_samples(z):
    # Use unique unordered pairs; symmetrize equal-position pairs at fit time.
    rows = []
    for (season, week, game), g in z.groupby(["season","week","game"]):
        players = list(g.itertuples())
        for i, a in enumerate(players):
            for b in players[i+1:]:
                relation, p1, p2 = relationship(a,b)
                x,y = (a.component_error,b.component_error) if a.position <= b.position else (b.component_error,a.component_error)
                rows.append((season,relation,p1,p2,x,y))
    return pd.DataFrame(rows,columns=["season","relation","p1","p2","x","y"])


def fit_correlations(pairs, season):
    out = {}
    for key, g in pairs[pairs.season.lt(season)].groupby(["relation","p1","p2"]):
        n = len(g)
        if n < 100:
            continue
        x,y = g.x.to_numpy(),g.y.to_numpy()
        if key[1] == key[2]:
            x,y = np.r_[x,y],np.r_[y,x]
        rho = np.corrcoef(x,y)[0,1]
        if np.isfinite(rho):
            out[key] = float(np.clip(rho*n/(n+100),-.8,.8))
    return out


def rank_reorder(samples, latent):
    # Same empirical samples and marginal means; only joint ordering changes.
    out=np.empty_like(samples)
    np.put_along_axis(out, np.argsort(latent,axis=1), np.sort(samples,axis=1),axis=1)
    return out


def corr_matrix(players, fit):
    n = len(players)
    mat = np.eye(n)
    for i,a in enumerate(players):
        for j in range(i+1,n):
            mat[i,j] = mat[j,i] = fit.get(relationship(a,players[j]),0.)
    val,vec = np.linalg.eigh(mat)
    mat = (vec*np.maximum(val,1e-6))@vec.T
    d = np.sqrt(np.diag(mat))
    return mat/np.outer(d,d)


def empirical_draws(g, hist, model, rng, latent):
    pools = {key:q[model+"_error"].to_numpy() for key,q in
             hist.groupby(["position",model+"_band"])}
    fallback = {pos:q[model+"_error"].to_numpy() for pos,q in hist.groupby("position")}
    samples=[]
    for row in g.itertuples():
        e=pools.get((row.position,getattr(row,model+"_band")),np.array([]))
        if len(e)<100:
            e=fallback[row.position]
        samples.append(getattr(row,model)+rng.choice(e,DRAWS))
    return rank_reorder(np.array(samples),latent)


def win(margin):
    return (margin>0).astype(float)+.5*(margin==0)


def summarize(z):
    baseline=z[z.model.eq("baseline_mean")].set_index(["week","trial"])
    rows=[]
    for model,g in z.groupby("model"):
        g=g.set_index(["week","trial"]).sort_index()
        b=baseline.reindex(g.index)
        diff=g.won-b.won
        wd=diff.groupby(level="week").sum()
        wn=diff.groupby(level="week").size()
        rng=np.random.default_rng(915)
        index=rng.integers(0,len(wd),size=(2000,len(wd)))
        boot=wd.to_numpy()[index].sum(axis=1)/wn.to_numpy()[index].sum(axis=1)
        rows.append(dict(model=model,n=len(g),wins=float(g.won.sum()),
                         win_rate=float(g.won.mean()),changed=int((g.pick!=b.pick).sum()),
                         net_wins=float(diff.sum()),improved=int((diff>0).sum()),worsened=int((diff<0).sum()),
                         points_delta=float((g.margin-b.margin).mean()),
                         brier=float(g.brier.mean()),weekly_bootstrap_delta_95=[float(v) for v in np.quantile(boot,[.025,.975])]))
    return rows


def run(root=Path("fi_audit")):
    z, hashes = forecasts(root)
    eligible = z[z.base.ge(z.position.map(FLOOR))]
    pairs=correlation_samples(eligible)
    records, results, diagnostics = [], [], []
    for season in range(2024,2027):
        hist=z[z.season.lt(season)]
        fit=fit_correlations(pairs,season)
        for week,g in eligible[eligible.season.eq(season)].groupby("week"):
            g=g.reset_index(drop=True)
            rng=np.random.default_rng([2027,season,int(week),0])
            rosters=np.random.default_rng([2027,season,int(week),1])
            latent=rng.standard_normal((len(g),DRAWS))
            bdraw=empirical_draws(g,hist,"base",rng,latent)
            cdraw=empirical_draws(g,hist,"component",rng,latent)
            dep=latent.copy()
            for _,q in g.groupby("game"):
                idx=q.index.to_numpy()
                mat=corr_matrix(list(q.itertuples()),fit)
                dep[idx]=np.linalg.cholesky(mat)@latent[idx]
            joint=rank_reorder(cdraw,dep)
            assert np.array_equal(np.sort(cdraw,axis=1),np.sort(joint,axis=1))
            actual=g.actual.to_numpy(); base=g.base.to_numpy(); comp=g.component.to_numpy()
            groups={pos:g.index[g.position.eq(pos)].to_numpy() for pos in FLOOR}
            rec=np.r_[groups["WR"],groups["TE"]]; flex=np.r_[groups["RB"],rec]
            if len(groups["QB"])<2 or len(groups["RB"])<4 or len(rec)<4:
                continue
            for trial in range(150):
                q=rosters.choice(groups["QB"],2,replace=False)
                rb=rosters.choice(groups["RB"],4,replace=False)
                wr=rosters.choice(rec,4,replace=False)
                f=np.setdiff1d(flex,np.r_[rb,wr])
                if len(f)<3:
                    continue
                f=rosters.choice(f,3,replace=False)
                own=np.array([q[0],*rb[:2],*wr[:2]])
                opp=np.array([q[1],*rb[2:],*wr[2:],f[2]])
                cand=f[:2]
                if abs(base[cand[0]]-base[cand[1]])>5:
                    continue
                assert len(set(np.r_[own,opp,cand]))==13
                observed=actual[own].sum()-actual[opp].sum()+actual[cand]
                winners=win(observed)
                probs=[]
                for draws in (bdraw,cdraw,joint):
                    margin=draws[own].sum(axis=0)-draws[opp].sum(axis=0)
                    probs.append(win(margin[None,:]+draws[cand]).mean(axis=1))
                picks=(np.argmax(base[cand]),np.argmax(probs[0]),np.argmax(comp[cand]),
                       np.argmax(probs[1]),np.argmax(probs[2]))
                # Brier on the same two candidate matchups regardless of selected action.
                for model,pick,prob in zip(MODELS,picks,(probs[0],probs[0],probs[1],probs[1],probs[2])):
                    records.append(dict(season=season,week=int(week),trial=trial,
                                        model=model,pick=int(pick),won=float(winners[pick]),
                                        margin=float(observed[pick]),brier=float(np.mean((prob-winners)**2))))
        sub=pd.DataFrame([r for r in records if r["season"]==season])
        results.append(dict(season=season,strategies=summarize(sub)))
        diagnostics.append(dict(season=season,fit_pairs=len(pairs[pairs.season.lt(season)]),
                                coefficients=[dict(relation=k[0],pair="-".join(k[1:]),rho=v) for k,v in sorted(fit.items())]))
    df=pd.DataFrame(records)
    # Week IDs across years must be distinct for pooled resampling.
    pooled=df.copy()
    pooled["week"]=pooled.season*100+pooled.week
    report=dict(experiment="FI-LINEUP-002",version="0.6.4",draws=DRAWS,
                raw_sha256=hashes,results=results,pooled=summarize(pooled),
                correlation_fits=diagnostics,
                limitations=["synthetic overlapping rosters, not actual leagues",
                  "observed participants and team assignments, not timestamped pregame inputs",
                  "six offensive slots; one close flex choice; no DST or kicker",
                  "fixed 50/50 forecast blend; empirical error pools; approximate shrunk Gaussian rank copula",
                  "weeks 1-14 with three previous observed games required",
                  "week-block bootstrap descriptive only; years reused in research",
                  "no external ESPN or sportsbook benchmark"])
    out=root/"normalized"
    out.mkdir(parents=True,exist_ok=True)
    df.to_csv(out/"unified_lineup_decisions.csv",index=False)
    (out/"unified_lineup_report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("UNIFIED_LINEUP_REPORT",json.dumps(report,allow_nan=False))

if __name__=="__main__":
    run()
