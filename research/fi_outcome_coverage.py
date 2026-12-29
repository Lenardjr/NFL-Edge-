"""FI-EDGE-005: audit recorded scoring with archived availability sources.
Frozen predictions, claims and lineups; never fill decision-time features.
Missing statistics despite any participation remain unresolved.
"""
import argparse, json, os
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_replay as s
import fi_season_availability as a
import fi_season_continuity as c
import fi_season_continuity_v2 as v2
import fi_waiver_edge_replay as w
import fi_drop_retention as d
import fi_breakout_frontier as f

TIERS=("recorded","inferred_bye","corroborated","continuity_bye","dual_report_sensitivity","extended_sensitivity")
RESULTS={"FI-EDGE-003":"fi_waiver_edge_replay","FI-EDGE-004":"fi_drop_retention"}
KEY=["season","format","seat","week"]
PKEY=KEY+["tier","arm","reference"]
PANELKEY=["season","week","pid"]
YEARS=range(2018,2026)
SCOPE={"2021-24":lambda t:t.season.between(2021,2024),"2025":lambda t:t.season.eq(2025)}
def load_manifest(dir,name):
    m=json.loads((Path(dir)/"summary.json").read_text())
    assert m==json.loads((Path("data/fi_draft_research")/name).read_text()),dir
    return m

def load_frozen(phase,dir):
    p=Path(dir);m=json.loads((p/"summary.json").read_text())
    assert m["experiment"]==phase and m["tests_pass"]
    for name,sha in m["file_sha"].items():
        assert c.digest(p/name)==sha,(phase,name)
    r=pd.read_csv(p/"focal_rosters.csv.gz",keep_default_na=False)
    pairs=pd.read_csv(p/"paired.csv.gz")
    assert len(r)==m["roster_weeks"] and len(pairs)==m["paired_rows"]
    assert not r.duplicated(KEY+["policy"]).any() and not pairs.duplicated(PKEY).any()
    for row in r.itertuples():
        line=row.starters.split("|") if row.starters else []
        assert len(line)==len(set(line)) and set(line)<=set(row.roster.split("|"))
    return r,pairs,m

def array_outcome(df,points):
    return np.array([[points.get((r.season,r.week+j,r.pid),np.nan) for j in range(3)] for r in df.itertuples()])
def labels(df,vals):
    hits=(vals>=df.position.map(d.START).to_numpy()[:,None]).sum(axis=1)
    missing=np.isnan(vals).sum(axis=1)
    return hits>=2, (hits<2)&(hits+missing>=2)
def label_stats(panel,scored,points):
    report=[];out=[]
    for tier in TIERS:
        vals=array_outcome(scored,points[tier]);hit,unres=labels(scored,vals)
        assert np.array_equal(hit,scored.documented)
        if tier=="recorded":
            assert np.allclose(vals,scored[["actual0","actual1","actual2"]],equal_nan=True)
            assert np.array_equal(unres,scored.unresolved)
        q=scored[PANELKEY+["position","retention_prob","position_prior"]].copy()
        q["tier"]=tier;q["documented"]=hit;q["unresolved"]=unres
        q["newly_resolved"]=scored.unresolved&~unres
        for j in range(3):q[f"actual{j}"]=vals[:,j]
        out.append(q)
        v=array_outcome(panel,points[tier]);ph,pu=labels(panel,v)
        assert np.array_equal(ph,panel.documented)
        if tier=="recorded":
            assert np.allclose(v,panel[["actual0","actual1","actual2"]],equal_nan=True)
            assert np.array_equal(pu,panel.unresolved)
        for y in YEARS:
            idx=panel.season.eq(y);jdx=q.season.eq(y);r=q[jdx];resolved=r[~r.unresolved]
            report.append(dict(tier=tier,season=y,panel=int(idx.sum()),panel_unresolved=int(pu[idx].sum()),
                panel_newly_resolved=int((panel.unresolved&~pu&idx).sum()),panel_positive=int(ph[idx].sum()),
                scored=len(r),scored_unresolved=int(r.unresolved.sum()),scored_newly_resolved=int(r.newly_resolved.sum()),
                resolved_brier=float(((resolved.retention_prob-resolved.documented)**2).mean()) if len(resolved) else None,
                resolved_position_brier=float(((resolved.position_prior-resolved.documented)**2).mean()) if len(resolved) else None))
    return report,pd.concat(out,ignore_index=True)

def rebuild(phase,r,old,points):
    log=[]
    for (y,fmt,seat,week),g in r.groupby(KEY,sort=True):
        y,seat,week=map(int,(y,seat,week))
        chosen={x.policy:set(x.starters.split("|")) if x.starters else set() for x in g.itertuples()}
        comps=w.COMPS if phase=="FI-EDGE-003" else d.contrasts({"teams":int(fmt.split("_")[0])})
        assert set(chosen)==set(w.ARMS if phase=="FI-EDGE-003" else d.ARMS)
        ids=set().union(*chosen.values())
        for tier in TIERS:
            p={i:points[tier][(y,week,i)] for i in ids if (y,week,i) in points[tier]}
            for aa,bb in comps:
                log.append(dict(season=y,format=fmt,seat=seat,week=week,tier=tier,arm=aa,reference=bb,
                    delta=s.paired_delta(chosen[aa],chosen[bb],p),changed=chosen[aa]!=chosen[bb]))
    new=pd.DataFrame(log);base=new[new.tier.isin(["recorded","inferred_bye"])]
    merged=base.merge(old,on=PKEY,validate="one_to_one",suffixes=("_new","_old"))
    assert len(merged)==len(base)==len(old)
    assert np.allclose(merged.delta_new,merged.delta_old,equal_nan=True,atol=1e-8)
    assert merged.changed_new.eq(merged.changed_old).all()
    # Every previously calculable contrast remains identical.
    z=new.merge(old.loc[old.tier.eq("recorded"),KEY+["arm","reference","delta"]],on=KEY+["arm","reference"],validate="many_to_one",suffixes=("","_old"))
    assert np.allclose(z.loc[z.delta_old.notna(),"delta"],z.loc[z.delta_old.notna(),"delta_old"],atol=1e-8)
    result=[];pair_result=[]
    for fmt,g in new.groupby("format"):
        for scope,select in SCOPE.items():
            h=g[select(g)]
            original=h[h.tier.eq("recorded")].pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta")
            for tier in TIERS:
                wide=h[h.tier.eq(tier)].pivot(index=["season","seat","week"],columns=["arm","reference"],values="delta")
                assert wide.index.equals(original.index) and wide.columns.equals(original.columns)
                common=wide.dropna();oc=original.dropna()
                assert oc.index.isin(common.index).all()
                added=common.loc[~common.index.isin(oc.index)]
                result.append(dict(phase=phase,format=fmt,scope=scope,tier=tier,total=len(wide),resolved=len(common),
                    added=len(added),means=[dict(arm=aa,reference=bb,mean=float(common[(aa,bb)].mean()) if len(common) else None,
                    newly_resolved_mean=float(added[(aa,bb)].mean()) if len(added) else None) for aa,bb in wide.columns]))
                for aa,bb in wide.columns:
                    x=wide[(aa,bb)];o=original[(aa,bb)];extra=x[o.isna()&x.notna()]
                    pair_result.append(dict(phase=phase,format=fmt,scope=scope,tier=tier,arm=aa,reference=bb,total=len(x),
                      resolved=int(x.notna().sum()),mean=float(x.mean()) if x.notna().any() else None,
                      added=len(extra),newly_resolved_mean=float(extra.mean()) if len(extra) else None))
    return new,result,pair_result,len(merged)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--source",default=".");ap.add_argument("--output",default="fi_outcome_coverage");args=ap.parse_args()
    root=Path(args.source).resolve();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True);os.chdir(root)
    a.self_test();c.self_test()
    frozen={phase:load_frozen(phase,dir) for phase,dir in RESULTS.items()}
    drop=Path(RESULTS["FI-EDGE-004"]);panel=pd.read_csv(drop/"retention-panel.csv.gz");scored=pd.read_csv(drop/"retention-scored.csv.gz")
    assert len(panel)==32237 and len(scored)==20349
    assert not panel.duplicated(PANELKEY).any() and not scored.duplicated(PANELKEY).any()
    assert set(map(tuple,scored[PANELKEY].to_numpy()))<=set(map(tuple,panel[PANELKEY].to_numpy()))
    keys=defaultdict(set);kinds=defaultdict(set)
    def add(y,j,p,kind):
        key=(int(y),int(j),p);keys[int(y)].add((int(j),p));kinds[key].add(kind)
    for row in panel.itertuples():
        for j in range(3):add(row.season,row.week+j,row.pid,"retention_window")
    for phase,(r,_,m) in frozen.items():
        for row in r.itertuples():
            for p in row.starters.split("|"):
                if p:add(row.season,row.week,p,phase)
    prior=Path("fi_draft_research");base=json.loads((prior/"summary.json").read_text())
    assert c.digest(prior/"summary.json")=="ffef4703e3d056255edaada29a91a618f2954f75a5753d74567b514303247bdf"
    for p in ("schedule.csv","master.csv"):a.verify_file(prior/p,base)
    load_manifest("fi_draft_expanded","expanded-run-49856068945-2.json")
    role=load_manifest("fi_draft_role","role-run-49859236730-1.json")
    availability=load_manifest("fi_season_availability","season-availability-run-50343655444-1.json")
    continuity=load_manifest("fi_season_continuity_v2","season-continuity-v2-run-50346430938-1.json")
    tp=Path("fi_draft_role/trades.csv");a.verify_file(tp,role)
    schedule=pd.read_csv(prior/"schedule.csv",low_memory=False);master=pd.read_csv(prior/"master.csv",low_memory=False)
    events,cross,td=c.trades(pd.read_csv(tp,low_memory=False),master)
    points={t:{} for t in TIERS};evrows=[];year_counts=[]
    for y in YEARS:
        ra=next(q for q in availability["sources"] if q["season"]==y)
        ia=next(q["injury"] for q in continuity["source_audit"] if q["season"]==y)
        paths={k:Path(f"fi_season_availability/raw/{k}_{y}.csv") for k in ("roster","snap")}
        paths["injury"]=Path(f"fi_season_continuity_v2/raw/injuries_{y}.csv")
        for k,p in paths.items():
            receipt=ra[k] if k!="injury" else ia
            assert receipt["status"]=="OK" and c.digest(p)==receipt["sha256"],(y,k)
        weekly=s.load_weeks(y);actual={(int(r.week),str(r.player_id)):float(r.fantasy_points_ppr) for r in weekly.itertuples()}
        rawteam={(int(r.week),str(r.player_id)):f.team(r.team) for r in weekly.itertuples()}
        game=a.schedule_index(schedule,y);dates=c.game_dates(schedule,y);assert set(game)==set(dates)
        candidate={p for _,p in keys[y]}
        rr,clubs=c.roster_data(pd.read_csv(paths["roster"],low_memory=False),y,candidate)
        snapraw=pd.read_csv(paths["snap"],low_memory=False)
        pfrs=set(master.loc[master.gsis_id.isin(candidate),"pfr_id"].dropna())
        snap,scross,diag=a.snap_index(snapraw[snapraw.pfr_player_id.isin(pfrs)],master,y,game)
        assert cross==scross
        injury,_=v2.injury_index(pd.read_csv(paths["injury"],low_memory=False),y)
        per=[]
        for week,p in sorted(keys[y]):
            key=(y,week,p);observed=(week,p) in actual;val=actual.get((week,p),np.nan)
            ev=a.evidence(week,p,rr,snap,cross,game,True)
            cont,club=c.continuity(week,p,ev,rr,clubs,dates,cross,events)
            inj=c.out_label(week,p,ev,rr,injury,dates,cross)
            t0=rawteam.get((week-1,p));t1=rawteam.get((week+1,p))
            old_bye=bool(t0 and t0==t1 and (week,t0) not in game)
            if ev=="missing_despite_participation":
                # Even if the old, weak adjacent-scoring rule suggests a bye,
                # preserve it only to reproduce the prior sensitivity.
                assert not any(c.accept(t,ev,cont,inj) for t in TIERS[2:])
            row=dict(season=y,week=week,pid=p,pools="|".join(sorted(kinds[key])),
                recorded=observed,points=val,evidence=ev,continuity=cont,injury=inj,old_bye=old_bye)
            for tier in TIERS:
                resolved=observed or (old_bye if tier=="inferred_bye" else c.accept(tier,ev,cont,inj))
                row[tier+"_resolved"]=resolved
                if resolved:points[tier][key]=val if observed else 0.
            per.append(row)
        evrows.extend(per);missing=[x for x in per if not x["recorded"]]
        year_counts.append(dict(season=y,unique=len(per),recorded=len(per)-len(missing),missing=len(missing),
            missing_evidence=dict(sorted(Counter(x["evidence"] for x in missing).items())),
            resolved={t:sum(x[t+"_resolved"] for x in per) for t in TIERS},
            positive_snap_missing=sum(x["evidence"]=="missing_despite_participation" for x in missing),
            prior_bye_conflict=sum(x["old_bye"] and x["evidence"]=="missing_despite_participation" for x in missing),
            nonzero_conflicts=sum(x["recorded"] and x["points"]!=0 and (x["evidence"] in a.STRICT or x["continuity"]=="inferred_bye" or x["injury"]=="out_and_inactive_status") for x in per)))
        print("AUDIT",year_counts[-1],flush=True)
    evidence=pd.DataFrame(evrows)
    evidence.to_csv(out/"player-week-evidence.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    # Use common and pair-specific samples; all previous resolved comparisons
    # must remain unchanged. No new policy or model fitting.
    coverage,labelsout=label_stats(panel,scored,points)
    labelsout.to_csv(out/"frozen-retention-outcomes.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    common=[];pair_stats=[];parity={}
    for phase,(r,old,_) in frozen.items():
        new,co,pa,n=rebuild(phase,r,old,points)
        common.extend(co);pair_stats.extend(pa);parity[phase]=dict(frozen_lineups=len(r),original_pair_rows=n)
        new.to_csv(out/f"{phase.lower()}-paired.csv.gz",index=False,compression={"method":"gzip","mtime":0})
    # The starter-only denominator is reported separately from broad panel.
    starter=evidence[evidence.pools.str.contains("FI-EDGE")];pool=[]
    for name,g in [("all",evidence),("starter_union",starter),("retention_window",evidence[evidence.pools.str.contains("retention_window")])]:
        for scope,sel in {"2018-25":lambda q:q.season.between(2018,2025),**SCOPE}.items():
            q=g[sel(g)];missing=q[~q.recorded]
            pool.append(dict(pool=name,scope=scope,unique=len(q),missing=len(missing),
              resolved={t:int(q[t+"_resolved"].sum()) for t in TIERS},missing_evidence={k:int(v) for k,v in missing.evidence.value_counts().sort_index().items()}))
    report=dict(experiment="FI-EDGE-005",status="AUDIT_ONLY_NO_POLICY_CHANGE",years=year_counts,pools=pool,
      retention_windows=coverage,common=common,pair_specific=pair_stats,parity=parity,
      panel_rows=len(panel),scored_rows=len(scored),tests_pass=True,decisions_unchanged=True,
      limitations=["Retrospective sources do not establish pregame availability.","Corroborated zero requires actual zero snaps or current/adjacent club bye; continuity bye is inferred from missing club snapshot, adjacent contracted club and schedule; transfers other than archived trades not excluded.",
        "OUT/inactive and broader status evidence are sensitivity only, not official game-day inactives.",
        "No missing positive-snap outcome is assumed zero; recorded point values retained.",
        "Synthetic repeated room-weeks are dependent; 2025 reused as chronological replication, no independent holdout."])
    (out/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("COVERAGE AUDIT PASS",parity,flush=True)
if __name__=="__main__":main()
