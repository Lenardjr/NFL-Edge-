"""FI-EDGE-008: opportunity path and selective same-position draft overrides.
Historical adjacent-ADP decisions, no simulated wait guarantee or league ownership.
Predeclared primary: 12-pick max gap, disjoint adjacent pairing, 65%/15-point gate.
"""
from pathlib import Path
import argparse, hashlib, json, os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.metrics import brier_score_loss
import fi_draft_decisions as d
import fi_draft_upside as du
import fi_breakout_frontier as f
POS=("QB","RB","WR","TE");EVAL=range(2022,2026)
GATE=.65;GAIN=15.;MAX_ADP=160
BASE=["log_adp","market","combined","blend"]
ROLE=["prior_opp_per_record","prior_recorded_weeks","prior_non_td_ppr_per_opp",
      "late_opp_change","late_ppr_change","previous_points","peer_departed_share","peer_arrived_share","draft_competition"]
PATH=["age","experience","rookie_pick_log","room_share","late_room_share","room_share_change",
      "opp_mean","late_opp_mean","opp_floor","late_peer_gap","nontd_per_opp","td_fraction"]
START={"QB":18.,"RB":12.,"WR":12.,"TE":10.}
OUTCOMES=["actual","starter_games","recorded_games"]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def archive():
    role_sha="c59d6f8ba189eb4cedaaaf5251f947389daf1bf0d5fde10a63c06dff5fd00ce5"
    assert sha(Path("fi_draft_role/predictions.csv"))==role_sha
    b=d.verified_inputs();old=Path("fi_draft_research");exp=Path("fi_draft_expanded")
    a=json.loads((old/"summary.json").read_text());e=json.loads((exp/"summary.json").read_text())
    assert sha(old/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    assert sha(exp/"summary.json")=="db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"
    master=old/"master.csv";assert sha(master)==a["receipts"]["master.csv"]["sha256"]
    bio=pd.read_csv(master,usecols=["gsis_id","birth_date","rookie_season","draft_year","draft_pick"]).rename(columns={"gsis_id":"pid"})
    assert not bio.pid.duplicated().any()
    b=b.merge(bio,on="pid",how="left",validate="many_to_one")
    birth=pd.to_datetime(b.birth_date,errors="coerce")
    asof=pd.to_datetime(b.season.astype(str)+"-08-01")
    b["age"]=(asof-birth).dt.days/365.2425
    b["experience"]=(b.season-b.rookie_season).where(b.rookie_season.le(b.season))
    b["rookie_pick_log"]=np.log1p(b.draft_pick.where(b.draft_year.eq(b.season)&b.draft_pick.gt(0)))
    b["log_adp"]=np.log(b.adp)
    frames=[];grades=[];sources={"role_predictions":role_sha,"master":sha(master)}
    cols=["player_id","season","week","season_type","position","team","attempts","carries","targets",
          "passing_tds","rushing_tds","receiving_tds","fantasy_points_ppr"]
    for y in range(2017,2026):
        name=f"weekly_{y}.csv";path=(old if y>=2021 else exp/"raw_older")/name
        receipt=(a["receipts"] if y>=2021 else e["new_receipts"])[name];assert sha(path)==receipt["sha256"];sources[name]=receipt["sha256"]
        q=pd.read_csv(path,usecols=cols,low_memory=False)
        assert set(q.season)=={y};q=q[q.season_type.eq("REG")&q.position.isin(POS)&q.player_id.notna()].copy()
        assert not q.duplicated(["player_id","week"]).any()
        assert np.isfinite(q[cols[6:]].to_numpy(float)).all()
        q["opp"]=np.where(q.position.eq("QB"),q.attempts+q.carries,.65*q.carries+1.5*q.targets)
        q["tdpts"]=4*q.passing_tds+6*(q.rushing_tds+q.receiving_tds)
        q["nontd"]=q.fantasy_points_ppr-q.tdpts
        room=q.groupby(["week","team","position"]).opp.transform("sum")
        q["share"]=(q.opp/room).where(room.gt(0))
        # Strongest peer in same team/position/week; absence of opportunities not
        # evidence of future depth chart, only historical recorded role.
        q=q.sort_values(["week","team","position","opp","player_id"],ascending=[1,1,1,0,1])
        r=q.groupby(["week","team","position"],sort=False).opp
        first=r.transform("first");second=r.transform(lambda x:x.iloc[1] if len(x)>1 else 0.)
        q["peer_gap"]=q.opp-np.where(r.cumcount().eq(0),second,first)
        q=q.sort_values(["player_id","week"]);q["hit"]=q.fantasy_points_ppr.ge(q.position.map(START))
        grade=q[q.week.le(17)].groupby("player_id").agg(starter_games=("hit","sum"),recorded_games=("week","size")).reset_index()
        grade["season"]=y;grades.append(grade.rename(columns={"player_id":"pid"}))
        rows=[]
        for pid,g in q.groupby("player_id",sort=False):
            # Prior role only; if team changed, use final-team records so prior-role
            # changes from different teams do not get conflated.
            last=g.iloc[-1];g=g[g.team.eq(last.team)&g.position.eq(last.position)]
            if g.empty:continue
            late=g.tail(4);early=g.iloc[:-4];opp=g.opp.sum()
            rows.append(dict(pid=pid,season=y+1,prior_source=y,room_share=g.share.mean(),late_room_share=late.share.mean(),
                room_share_change=late.share.mean()-early.share.mean() if len(early)>=3 and len(late)>=3 else np.nan,
                opp_mean=g.opp.mean(),late_opp_mean=late.opp.mean(),opp_floor=g.opp.quantile(.25),
                late_peer_gap=late.peer_gap.mean(),nontd_per_opp=g.nontd.sum()/opp if opp>=15 else np.nan,
                td_fraction=g.tdpts.sum()/g.fantasy_points_ppr.sum() if g.fantasy_points_ppr.sum()>=20 else np.nan))
        frames.append(pd.DataFrame(rows))
    x=b.merge(pd.concat(frames),on=["season","pid"],how="left",validate="many_to_one")
    assert x.loc[x.prior_source.notna(),"prior_source"].eq(x.loc[x.prior_source.notna(),"season"]-1).all()
    x=x.merge(pd.concat(grades),on=["season","pid"],how="left",validate="many_to_one")
    return x,sources
def pairs(x,gap,offset,with_grade=True):
    rows=[]
    for (y,p),g in x[x.adp.le(MAX_ADP)].groupby(["season","position"],sort=True):
        g=g.sort_values(["adp","player_id"])
        v=list(g.itertuples(index=False))
        for i in range(offset,len(v)-1,2):
            a,b=v[i:i+2]
            if not 0<b.adp-a.adp<=gap:continue
            row=dict(season=y,position=p,early_id=a.player_id,late_id=b.player_id,
                early_name=a.name,late_name=b.name,early_adp=a.adp,late_adp=b.adp,
                early_history=bool(pd.notna(a.previous_points)),late_history=bool(pd.notna(b.previous_points)))
            for col in BASE+ROLE+PATH:
                j,k=getattr(a,col),getattr(b,col)
                row[col+"_diff"]=k-j
                row[col+"_missing_diff"]=int(pd.isna(k))-int(pd.isna(j))
            # Grade only after features are constructed; labels not available for pick.
            if with_grade:
                for col in OUTCOMES:
                    row[col+"_early"]=getattr(a,col);row[col+"_late"]=getattr(b,col)
                row["actual_gap"]=b.actual-a.actual
            rows.append(row)
    return pd.DataFrame(rows)
def fields(cols):
    return [c+s for c in cols for s in ("_diff","_missing_diff")]
def trainfit(tr,te,cols):
    # Use a direct pair outcome model; all fitting/imputation/scaling prior years.
    x,y=du.matrix(tr,te,fields(cols))
    winner=tr.actual_gap.gt(0).astype(int)
    assert tr.season.max()<te.season.min() and winner.nunique()==2
    prob=LogisticRegression(C=.25,solver="lbfgs",max_iter=1500,tol=1e-9).fit(x,winner).predict_proba(y)[:,1]
    gain=Ridge(alpha=30).fit(x,tr.actual_gap).predict(y)
    return prob,gain
def replay(x,gap,offset):
    pool=pairs(x,gap,offset);assert not pool.duplicated(["season","position","early_id"]).any()
    # Perturb every target outcome to prove pair features unchanged.
    mut=x.assign(actual=99999.,starter_games=777.,recorded_games=777.)
    pd.testing.assert_frame_equal(pairs(x,gap,offset,False),pairs(mut,gap,offset,False))
    result=[]
    for year in EVAL:
        tr0=pool[pool.season.lt(year)&pool.actual_gap.notna()&pool.actual_gap.ne(0)]
        te0=pool[pool.season.eq(year)]
        for p in POS:
            tr=tr0[tr0.position.eq(p)];te=te0[te0.position.eq(p)].copy()
            assert len(tr)>=10
            # Compare market+existing rolling forecasts to incremental historical role path.
            for m,c in [("base",BASE),("role",BASE+ROLE),("path",BASE+ROLE+PATH)]:
                te[m+"_prob"],te[m+"_gain"]=trainfit(tr,te,c)
            te["adp"]=False
            te["combined_override"]=te.combined_diff.gt(0)
            for m in ("base","role","path"):
                te[m+"_override"]=te[m+"_prob"].ge(.5)
                te[m+"_gate"]=te[m+"_prob"].ge(GATE)&te[m+"_gain"].ge(GAIN)
            result.append(te.assign(max_gap=gap,offset=offset))
    return pd.concat(result,ignore_index=True)
def summarize(pred):
    results=[];cal=[]
    policies=["adp","combined_override","base_override","role_override","path_override","base_gate","role_gate","path_gate"]
    for (gap,offset),g in pred.groupby(["max_gap","offset"]):
        for scope,h in [("2022-24",g[g.season.lt(2025)]),("2025",g[g.season.eq(2025)]),("all",g)]:
            for pos,z in [("ALL",h),*list(h.groupby("position"))]:
                q=z[z.actual_gap.notna()]
                for m in policies:
                    override=q[m];change=q.actual_gap.where(override,0.)
                    common=q[q.starter_games_early.notna()&q.starter_games_late.notna()]
                    sg=(common.starter_games_late-common.starter_games_early).where(common[m],0.)
                    results.append(dict(max_gap=gap,offset=offset,scope=scope,position=pos,policy=m,
                        attempted=len(z),resolved=len(q),overrides=int(override.sum()),unresolved_overrides=int(z[m].sum()-override.sum()),
                        wins=int((override&q.actual_gap.gt(0)).sum()),losses=int((override&q.actual_gap.lt(0)).sum()),
                        correct=int(((override&q.actual_gap.gt(0))|(~override&q.actual_gap.lt(0))).sum()),ties=int(q.actual_gap.eq(0).sum()),
                        total_gain=float(change.sum()),mean_gain=float(change.mean()) if len(q) else None,
                        big_gains=int((override&q.actual_gap.ge(50)).sum()),big_losses=int((override&q.actual_gap.le(-50)).sum()),
                        starter_pairs=len(common),starter_games_gain=float(sg.sum()),yearly_gain=change.groupby(q.season).sum().to_dict()))
                for m in ["base","role","path"]:
                    q2=q[q.actual_gap.ne(0)]
                    if len(q2):cal.append(dict(max_gap=gap,offset=offset,scope=scope,position=pos,model=m,n=len(q2),
                        brier=float(brier_score_loss(q2.actual_gap.gt(0),q2[m+"_prob"]))))
    return results,cal
def posthoc(pred):
    # Audit only, not a policy, to expose missing-history risk and overconfidence.
    q=pred[pred.max_gap.eq(12)&pred.offset.eq(0)&pred.actual_gap.notna()].copy()
    q["coverage"]=np.select([q.early_history&q.late_history,q.early_history&~q.late_history,
                              ~q.early_history&q.late_history],["both","earlier_only","later_only"],default="neither")
    history=[];cal=[]
    for name,g in q.groupby("coverage"):
        for policy in ["combined_override","base_override","role_override","path_override","path_gate"]:
            pick=g[g[policy]]
            history.append(dict(coverage=name,policy=policy,pairs=len(g),overrides=len(pick),wins=int(pick.actual_gap.gt(0).sum()),
                                mean_points=float(pick.actual_gap.mean()) if len(pick) else None,total_points=float(pick.actual_gap.sum())))
    for model in ["base","role","path"]:
        q["bin"]=pd.cut(q[model+"_prob"],[0,.35,.5,.65,.8,1.],include_lowest=True)
        for name,g in q.groupby("bin",observed=True):
            cal.append(dict(model=model,bin=str(name),n=len(g),mean_probability=float(g[model+"_prob"].mean()),
                            observed_win=float(g.actual_gap.gt(0).mean())))
    return dict(history=history,calibration_bins=cal)
def main():
    a=argparse.ArgumentParser();a.add_argument("--source",default=".");a.add_argument("--output",default="fi_edge_pair_opportunity")
    args=a.parse_args();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(Path(args.source).resolve())
    x,sources=archive()
    p=pd.concat([replay(x,g,o) for g,o in [(12,0),(12,1),(24,0)]],ignore_index=True)
    s,c=summarize(p)
    # No selected output from 2026; all archived prices pre-season, historical features as-of.
    manifest=f.cleanjson(dict(experiment="FI-EDGE-008",status="DEVELOPMENT_NO_PROMOTION",
        evaluation=list(EVAL),primary={"max_gap":12,"offset":0},sensitivity=[[12,1],[24,0]],
        gate={"probability":GATE,"points":GAIN},max_adp=MAX_ADP,features={"market":BASE,"role":ROLE,"path":PATH},
        start_thresholds=START,source_digests=sources,mutation_pass=True,results=s,calibration=c,posthoc_diagnostics=posthoc(p),
        limitations=["Retrospective reused seasons; historical archived ADP not actual draft-room availability.",
          "Disjoint adjacent pairs within position/year, not team roster optimization; offset/width sensitivities overlap.",
          "Recorded season PPR normalized to 17 games in archive; starter thresholds count documented weeks 1-17, not actual selected starters.",
          "Historical prior role proxy, not a verified current depth chart; red-zone, future injury, and free-agent roster changes unavailable in this study.",
          "Gate fixed before grading; not mathematically calibrated win odds; missing scores ungraded, no zero imputation."]))
    (out/"summary.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n")
    compact={k:v for k,v in manifest.items() if k not in ("results","calibration")}
    compact["results"]=[r for r in manifest["results"] if r["position"]=="ALL" or
        (r["max_gap"]==12 and r["offset"]==0 and r["scope"]=="all")]
    compact["calibration"]=[r for r in manifest["calibration"] if r["position"]=="ALL"]
    (out/"compact-receipt.json").write_text(json.dumps(compact,separators=(",",":"),allow_nan=False)+"\n")
    p.to_csv(out/"pair-decisions.csv.gz",index=False,compression={"method":"gzip","mtime":0},float_format="%.8f")
    print(json.dumps(f.cleanjson([q for q in s if q["position"]=="ALL" and q["policy"] in ("adp","combined_override","base_gate","role_gate","path_gate")]),indent=2),flush=True)
if __name__=="__main__":main()
