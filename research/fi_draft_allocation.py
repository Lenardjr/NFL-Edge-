"""FI-DRAFT-013: decomposed workload/efficiency forecasts plus date-qualified room scenarios.
Development only. 2018–19 seed training; 2020–25 rolling evaluation, no 2026 outcomes.
No mutable ADP team fields. Timestamped preseason room scenarios are a separate 2025 pilot.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import fi_draft_decisions as d
import fi_draft_misvaluation as m
import fi_draft_participation as p
import fi_draft_backfield as b
import fi_draft_vacancy as v
from fi_draft_baseline import clean

OUT=Path("fi_draft_allocation")
MARK=["market","log_adp"]
HISTORY=["recent_records","recent_opp_rate","recent_non_td_eff","recent_td_eff",
         "peak_records","peak_opp_rate","point_drop","late_opp_change","draft_age",
         "recent_off_games","recent_mean_off_share","recent_reserve_games"]
ROOM=["team_rb_opp","own_prior_room_share","trade_departed_share","trade_incoming_opp","drafted_peer_top100"]
FIELDS={
 "market_factor":MARK,
 "history_factor":HISTORY,
 "hybrid_factor":MARK+HISTORY,
 "hybrid_room_factor":MARK+HISTORY+ROOM,
 "hybrid_snap_factor":MARK+HISTORY+ROOM,
 "hybrid_direct":MARK+HISTORY+ROOM
}
ALPHA=10.
MIXES={"history_heavy":.25,"balanced":.50,"rank_heavy":.75}
RESERVE=.10
BUDGET_SHRINK=.25

def design(train,test,fields):
    xx=train[fields].to_numpy(float);zz=test[fields].to_numpy(float)
    cols=[];pred=[]
    for x,y in zip(xx.T,zz.T):
        valid=np.isfinite(x);mean=x[valid].mean() if valid.any() else 0.
        sd=max(x[valid].std(),1e-6) if valid.any() else 1.
        cols.extend([np.clip((np.where(valid,x,mean)-mean)/sd,-4,4),~valid])
        pred.extend([np.clip((np.where(np.isfinite(y),y,mean)-mean)/sd,-4,4),~np.isfinite(y)])
    return np.column_stack([np.ones(len(train)),*cols]),np.column_stack([np.ones(len(test)),*pred])

def ridge(train,test,fields,target,lo,hi,weight=None):
    q=train[np.isfinite(train[target])].copy()
    assert len(q)>=15,(target,len(q))
    x,z=design(q,test,fields)
    y=q[target].to_numpy(float)
    w=np.ones(len(q)) if weight is None else q[weight].to_numpy(float)
    assert np.isfinite(w).all() and (w>0).all()
    w=w/w.mean(); penalty=np.eye(x.shape[1])*ALPHA;penalty[0,0]=0
    beta=np.linalg.solve(x.T@(w[:,None]*x)+penalty,x.T@(w*y))
    return np.clip(z@beta,lo,hi)

def targets(j,part):
    # Target-only observations; excluded from all features. Participation subset
    # conditions on sufficiently covered status/snap records, not medical health.
    q=j.merge(part[["season","pid","participation_covered","off_games","mean_off_share"]],
              on=["season","pid"],how="left",validate="many_to_one")
    q["target_rate"]=q.grade_opp/q.grade_records
    q["target_eff"]=np.where(q.grade_opp.ge(15),q.actual/q.grade_opp,np.nan)
    q["eff_weight"]=q.grade_opp.clip(15,300)
    q["target_intensity"]=q.grade_opp/(q.off_games*q.mean_off_share)
    q.loc[~q.participation_covered.eq(True),"target_intensity"]=np.nan
    return q

def predict(train,test):
    assert train.season.max()<test.season.min()
    out=[]
    def add(name,points,opp=None,games=None,rate=None,eff=None,share=None):
        f=pd.DataFrame(dict(model=name,projected_points=points,
            projected_opp=np.nan if opp is None else opp,
            projected_games=np.nan if games is None else games,
            projected_rate=np.nan if rate is None else rate,
            projected_efficiency=np.nan if eff is None else eff,
            projected_snap_share=np.nan if share is None else share),index=test.index)
        out.append(f)
    add("market",test.market)
    add("prior_season",test.recent_points,test.recent_opp,test.recent_records,test.recent_opp_rate)
    for name,fields in FIELDS.items():
        if name=="hybrid_direct":
            pts=ridge(train,test,fields,"actual",0,450)
            opp=ridge(train,test,fields,"grade_opp",0,450)
            add(name,pts,opp);continue
        eff=ridge(train,test,fields,"target_eff",.2,1.6,weight="eff_weight")
        if name=="hybrid_snap_factor":
            snap=train[train.participation_covered.eq(True)].copy()
            games=ridge(snap,test,fields,"off_games",1,17)
            share=ridge(snap,test,fields,"mean_off_share",.02,.95)
            intensity=ridge(snap,test,fields,"target_intensity",0,45)
            rate=share*intensity
            opp=games*rate
            add(name,opp*eff,opp,games,rate,eff,share)
        else:
            games=ridge(train,test,fields,"grade_records",1,17)
            rate=ridge(train,test,fields,"target_rate",0,32)
            opp=games*rate
            add(name,opp*eff,opp,games,rate,eff)
    return pd.concat(out)

def metrics(g):
    q=g[g.actual.notna()].copy()
    pts=q.projected_points-q.actual
    vol=q[q.projected_opp.notna()&q.grade_opp.notna()]
    e=vol.projected_opp-vol.grade_opp
    snap=q[q.participation_covered.eq(True)&q.projected_snap_share.notna()]
    return clean(dict(slots=len(g),resolved=len(q),points_mae=pts.abs().mean(),points_bias=pts.mean(),
        opp_n=len(vol),opp_mae=e.abs().mean(),opp_bias=e.mean(),
        recorded_games_mae=(q.projected_games-q.grade_records).abs().mean() if g.model.iloc[0]!="hybrid_snap_factor" else None,
        offensive_games_mae=(snap.projected_games-snap.off_games).abs().mean(),
        snap_share_mae=(snap.projected_snap_share-snap.mean_off_share).abs().mean(),
        snap_qualified_n=len(snap),by_year={str(y):float((h.projected_points-h.actual).abs().mean()) for y,h in q.groupby("season")}))

def ranking(g,n):
    q=g.assign(surplus=g.projected_points-g.market).sort_values(["season","surplus","adp","player_id"],ascending=[True,False,True,True]).groupby("season").head(n)
    h=q[q.actual.notna()]
    return clean(dict(slots=len(q),resolved=len(h),hits=int(h.event.sum()),mean_surplus=(h.actual-h.market).mean(),
          mean_actual=h.actual.mean(),volume_hits=int(h.volume_event.sum())))

def snapshot_allocate(y,snap,room,hist):
    """Conserve fixed prior-year team budget; known players + unknown/reserve.
    Rank-prior weight exp(-.9*(rank-1)), FB small fixed .04. History weights
    use previous 3 seasons (decayed); all snapshot identities get a rank prior.
    These fixed scenario assumptions are NOT fitted/validated probabilities."""
    recent=hist[hist.season.eq(y-1)]
    prior_rb=room.groupby("pid").opp.sum()
    # Efficiency aggregate restricted to prior-year identified RB/FB players.
    ids=set(prior_rb.index)
    r=recent[recent.pid.isin(ids)&recent.opp.gt(0)]
    league_eff=r.points.sum()/r.opp.sum()
    league_room=room.groupby("team").opp.sum()
    assert len(league_room)==32
    past=hist[hist.season.between(y-3,y-1)].copy()
    past["w"]=.5**(y-1-past.season)
    past["weighted_opp"]=past.w*past.opp
    past["weighted_points"]=past.w*past.points
    # Fixed 100 pseudo-opportunities at prior league efficiency; even rookies get a
    # league proxy, not assumed zero productivity. Missing player IDs stay anonymous.
    pooled=past.groupby("pid")[["weighted_opp","weighted_points"]].sum()
    assert not snap[snap.gsis_id.notna()].gsis_id.duplicated().any()
    rows=[];ledgers=[]
    for team,s in snap.groupby("team"):
        s=s.copy();rank=s.pos_rank.to_numpy(float);rb=s.pos_abb.eq("RB").to_numpy()
        assert np.isfinite(rank).all() and (rank>=1).all()
        rankw=np.where(rb,np.exp(-.9*(rank-1)),.04)
        rankw=rankw/rankw.sum()
        # Weighted historical workload per season: 1, .5, .25 (missing seasons
        # reduce weight; rank allocation supplies some evidence for newcomers).
        opp=s.gsis_id.map(pooled.weighted_opp).fillna(0).to_numpy(float)/1.75
        h=opp/opp.sum() if opp.sum()>0 else rankw
        eff=(s.gsis_id.map(pooled.weighted_points).fillna(0).to_numpy(float)+100*league_eff)/(s.gsis_id.map(pooled.weighted_opp).fillna(0).to_numpy(float)+100)
        budget=(1-BUDGET_SHRINK)*league_room[team]+BUDGET_SHRINK*league_room.median()
        for label,mix in MIXES.items():
            weights=(1-mix)*h+mix*rankw
            alloc=budget*(1-RESERVE)*weights
            assert np.isclose(alloc.sum()+budget*RESERVE,budget)
            assert np.all(alloc>=0)
            ledgers.append(dict(season=y,team=team,scenario=label,total_budget=budget,
                assigned_volume=alloc.sum(),reserve_volume=budget*RESERVE,players=len(s),known_ids=int(s.gsis_id.notna().sum())))
            for k,(_,x) in enumerate(s.iterrows()):
                rows.append(dict(season=y,team=team,pid=x.gsis_id,name=x.player_name,position=x.pos_abb,
                    rank=x.pos_rank,scenario=label,prior_weighted_volume=opp[k],ppr_per_opp=eff[k],
                    projected_opp=alloc[k],projected_points=alloc[k]*eff[k],budget=budget))
    return pd.DataFrame(rows),pd.DataFrame(ledgers)

def main():
    z=d.verified_inputs();hist=m.read_weekly();base=m.assemble(z,hist)
    part,weekly,age=p.source_evidence(z);j=p.add_profiles(base,hist,part,age)
    room,teams,players,coverage=b.build_rooms(z)
    j=j.merge(room,on=["season","player_id"],validate="one_to_one")
    j=targets(j,part);eligible=j[j.recent_points.notna()].copy()
    preds=[];train_coverage=[]
    for y in m.EVAL:
        train=eligible[eligible.season.lt(y)&eligible.actual.notna()&eligible.grade_opp.notna()&eligible.grade_records.gt(0)].copy()
        test=eligible[eligible.season.eq(y)].copy()
        pr=predict(train,test)
        perturbed=test.assign(actual=9999.,grade_opp=9999.,grade_records=9999.,event=1.,volume_event=1.,
                 target_rate=9999.,target_eff=9999.,target_intensity=9999.,off_games=9999.,mean_off_share=9999.,participation_covered=False)
        pd.testing.assert_frame_equal(pr,predict(train,perturbed))
        cols=["season","player_id","pid","name","adp","market","actual","grade_opp","grade_records","event","volume_event",
              "rebound_flag","recent_points","recent_opp","participation_covered","off_games","mean_off_share"]
        preds.append(pr.join(test[cols]))
        train_coverage.append(dict(season=y,train=len(train),snap_train=int(train.participation_covered.eq(True).sum()),test=len(test)))
        print("ALLOCATION_YEAR",train_coverage[-1],flush=True)
    pred=pd.concat(preds,ignore_index=True)
    assert not pred.duplicated(["season","player_id","model"]).any()
    disc=pred[pred.adp.between(m.ADP_MIN,m.ADP_MAX)]
    assert disc.groupby("model").size().eq(168).all()
    result={cohort:{k:metrics(g) for k,g in t.groupby("model")} for cohort,t in [("all_prior_history",pred),("discounted",disc)]}
    runs={k:ranking(g,5) for k,g in disc.groupby("model")}
    # Same 2025 pre-sample snapshot as phase 12 (no 2025 scoring in allocation).
    _,_,_,orig,expanded=b.source_for_rooms(z)
    s25,r25=v.snap(2025,v.cutoff(2025))
    s26,r26=v.snap(2026,pd.Timestamp("2026-08-30",tz="UTC"))
    a25,l25=snapshot_allocate(2025,s25,b.historical_room(2025,orig,expanded),hist)
    a26,l26=snapshot_allocate(2026,s26,b.historical_room(2026,orig,expanded),hist)
    # Mutation check: target-year history cannot change a snapshot projection.
    altered=hist.copy();altered.loc[altered.season.eq(2025),["points","opp"]]=99999.
    test_alloc,_=snapshot_allocate(2025,s25,b.historical_room(2025,orig,expanded),altered)
    pd.testing.assert_frame_equal(a25,test_alloc)
    g25=disc[disc.season.eq(2025)&disc.model.eq("market")].copy()
    pilot=[];summary_pilot={}
    for label in MIXES:
        q=a25[a25.scenario.eq(label)&a25.pid.notna()].copy()
        assert not q.pid.duplicated().any()
        cols=["pid","team","rank","projected_opp","projected_points","ppr_per_opp","budget","scenario"]
        g=g25.drop(columns=["projected_opp","projected_points"]).merge(q[cols],on="pid",how="left",validate="one_to_one")
        g["model"]=label;g["mapped"]=g.projected_points.notna()
        # Evaluate only mapped observations; compare baselines on exact same names.
        h=g[g.mapped]
        same=disc[disc.season.eq(2025)&disc.pid.isin(h.pid)]
        summary_pilot[label]=dict(coverage=int(g.mapped.sum()),slots=len(g),metrics=metrics(h),
          common_baselines={k:metrics(t) for k,t in same.groupby("model")},top5=ranking(h,5))
        pilot.append(g)
    case_names=["Chuba Hubbard","Chase Brown"]
    ids=z[z.season.eq(2025)&z.name.isin(case_names)][["name","pid"]].drop_duplicates()
    cases=a26.merge(ids.rename(columns={"name":"case_name"}),on="pid",validate="many_to_one")
    assert len(cases)==6
    summary=clean(dict(experiment="FI-DRAFT-013",status="EXPLORATORY_REUSED_SEASONS_NO_PROMOTION",
        evaluation=list(m.EVAL),models=FIELDS,alpha=ALPHA,train_coverage=train_coverage,metrics=result,
        discounted_top5=runs,depth_snapshot_2025=r25,depth_snapshot_2026=r26,depth_pilot=summary_pilot,
        scenario_assumptions=dict(rank_mix=MIXES,unknown_reserve=RESERVE,median_budget_shrink=BUDGET_SHRINK,
         efficiency_pseudo_opportunities=100,rank_weight="exp(-0.9*(rank-1)); FB .04"),
        development_case_2026=cases.to_dict("records"),
        limitations=["Reused seasons, exploratory, no independent holdout. Fit all prior-history RBs from prior years only; report discounted and all prior-history separately. 2 discounted outcomes unresolved; no zero imputation.",
          "Recorded statistical weeks are not games healthy/active; snap model uses target training rows with corroborated coverage only, selection bias possible. No medical inference. Multiplying point components estimates a projection, not a calibrated distribution.",
          "2018 seed prior-snap features sparse. Trade-only room contains no full free-agent roster; prior-team proxy may be wrong. No ADP team tags.",
          "Preseason depth pilot one year, fixed scenario assumptions and incomplete chart membership. Not trained on historical depth ordinal. Team budget conserved including 10% reserve. Scenario spread not a probability interval; rank/touch split assumptions not empirically calibrated.",
          "2026 case selected retrospectively, uses prior weekly and timestamped Aug 29 chart only, never 2026 outcomes or numeric ADP. Not claimed historical prediction."]))
    OUT.mkdir(exist_ok=True)
    pred.to_csv(OUT/"rolling_predictions.csv",index=False)
    pd.concat([a25,a26]).to_csv(OUT/"depth_allocations.csv",index=False)
    pd.concat([l25,l26]).to_csv(OUT/"team_budget_ledger.csv",index=False)
    pd.concat(pilot).to_csv(OUT/"depth_2025_evaluation.csv",index=False)
    cases.to_csv(OUT/"case_2026.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    print("ALLOCATION_RESULTS",json.dumps(summary),flush=True)
if __name__=="__main__":main()
