"""FI-DRAFT-012: verified peer departure + rebound, descriptive (no model fitting).
Older dated source ledger covers entire fixed rebound cohort; not a complete roster.
2025 cutoff is strictly before the ADP sample. 2026 is development case only.
"""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
import fi_draft_decisions as d
import fi_draft_misvaluation as m
import fi_draft_participation as p
import fi_draft_backfield as b
import fi_season_availability as a
from fi_draft_baseline import clean
OUT=Path("fi_draft_vacancy")
SOURCE=Path("fi_draft_backfield_ci")
RECEIPT=Path("data/fi_draft_research/backfield-run-50849960133-1.json")
EVIDENCE=Path(__file__).with_name("fi_draft_vacancy_evidence.csv")
THRESH=.20
def cutoff(y):
    path=(m.OLD if y>=2022 else m.EXP/"raw_older")/f"adp_{y}.json"
    return pd.Timestamp(json.loads(path.read_text())["meta"]["start_date"],tz="UTC")
def snap(y,cut):
    manifest=json.loads(RECEIPT.read_text())
    assert manifest==json.loads((SOURCE/"summary.json").read_text())
    rec=next(x for x in manifest["depth_audit"] if x["season"]==y)
    path=SOURCE/"depth_raw"/f"depth_charts_{y}.csv.gz"
    p.verify_digest(path,rec["receipt"])
    z=pd.read_csv(path,low_memory=False)
    z["stamp"]=pd.to_datetime(z.dt,utc=True,errors="raise")
    j=z[z.stamp.lt(cut)].copy()
    j=j[j.stamp.eq(j.groupby("team").stamp.transform("max"))]
    assert j.team.nunique()==32
    j=j[j.pos_abb.isin(["RB","FB"])].copy()
    j["team"]=j.team.map(a.team);assert j.team.nunique()==32
    j["pos_rank"]=pd.to_numeric(j.pos_rank,errors="coerce")
    assert j.stamp.lt(cut).all()
    return j,dict(season=y,cutoff=str(cut),earliest=str(j.stamp.min()),latest=str(j.stamp.max()),teams=j.team.nunique(),rows=len(j),digest=rec["receipt"]["sha256"])
def unique_team(v,pid):
    q=v[v.gsis_id.eq(pid)]
    return q.team.iloc[0] if q.team.nunique()==1 else None
def high_peers(room,team,pid):
    h=room[room.team.eq(team)]; total=h.opp.sum()
    return h[(h.pid.ne(pid))&(h.opp.ge(THRESH*total))].copy(),total
def snapshot_features(room,v,pid,team):
    h=room[room.team.eq(team)];total=h.opp.sum()
    peer=h[h.pid.ne(pid)].copy()
    peer["new_team"]=[unique_team(v,q) for q in peer.pid]
    known=peer.new_team.notna()
    departed=peer[known&peer.new_team.ne(team)].copy()
    unknown=peer[~known]; retained=peer[known&peer.new_team.eq(team)]
    assert np.isclose(peer.opp.sum(),departed.opp.sum()+unknown.opp.sum()+retained.opp.sum())
    cand_team=unique_team(v,pid)
    cand=v[v.gsis_id.eq(pid)&v.team.eq(cand_team)&v.pos_abb.eq("RB")]
    ranks=cand.pos_rank.dropna().unique()
    rank=float(ranks[0]) if len(ranks)==1 else np.nan
    high=peer[peer.opp.ge(THRESH*total)]
    high_dep=departed[departed.opp.ge(THRESH*total)]
    high_unknown=high[high.new_team.isna()]
    status=("candidate_moved" if cand_team is not None and cand_team!=team else
        "no_high_peer" if not len(high) else
        "unknown" if cand_team is None else
        "documented_departure" if len(high_dep) else
        "unknown" if len(high_unknown) else "documented_retained")
    # Incoming volume is a descriptive offset, not a projection; transitions
    # for ambiguous IDs are unknown. Prior-team FBs counted consistently.
    incoming_ids=[q for q in v.loc[v.team.eq(team)&v.gsis_id.notna(),"gsis_id"].unique() if q!=pid and unique_team(v,q)==team]
    inc=room[room.team.ne(team)&room.pid.isin(incoming_ids)].opp.sum()
    return dict(candidate_team=cand_team,rb_rank=rank,high_status=status,high_peer_count=len(high),
       prior_room_opp=total,own_prior_opp=h.loc[h.pid.eq(pid),"opp"].sum(),
       departed_share=departed.opp.sum()/total,unresolved_share=unknown.opp.sum()/total,
       incoming_prior_opp=inc,net_context_opp=departed.opp.sum()-inc,
       departure_high_peer_ids=";".join(high_dep.pid),
       departed_player_ids=";".join(departed.pid),retained_player_ids=";".join(retained.pid),
       unresolved_player_ids=";".join(unknown.pid))
def summarize(g):
    q=g[g.actual.notna()]
    return dict(slots=len(g),resolved=len(q),hits=int(q.event.sum()),mean_surplus=(q.actual-q.market).mean(),
       mean_opp_change=(q.grade_opp-q.recent_opp).mean(),opp_growth_50=int((q.grade_opp-q.recent_opp>=50).sum()))
def main():
    # Verify upstream archive, reconstruct features and cohort from independently pinned raw inputs.
    z=d.verified_inputs();hist=m.read_weekly();j=m.assemble(z,hist)
    part,weekly,age=p.source_evidence(z);j=p.add_profiles(j,hist,part,age)
    cohort=j[j.season.isin(m.EVAL)&j.adp.between(m.ADP_MIN,m.ADP_MAX)&j.recent_points.notna()].copy()
    assert len(cohort)==168 and int(cohort.rebound_flag.sum())==33
    _,_,_,orig,expanded=b.source_for_rooms(z)
    rooms={y:b.historical_room(y,orig,expanded) for y in range(2020,2027)}
    # Manual dated evidence cannot see outcomes through this function.
    manual=pd.read_csv(EVIDENCE,dtype=str).fillna("")
    assert not manual.duplicated(["season","pid"]).any()
    manual["season"]=manual.season.astype(int)
    manual=manual.set_index(["season","pid"])
    old=cohort[cohort.rebound_flag&cohort.season.lt(2025)]
    records=[];used=set()
    for x in old[["season","pid","prior_team","name","adp"]].itertuples():
        high,total=high_peers(rooms[x.season],a.team(x.prior_team),x.pid)
        key=(x.season,x.pid); flags=set(high.pid)
        if not flags:
            assert key not in manual.index
            status="no_high_peer";dep=0.
        else:
            assert key in manual.index,key;used.add(key)
            q=manual.loc[key];peerids=set(filter(None,q.peer_ids.split(";")))
            assert peerids.issubset(flags)
            for date,url in [(q.candidate_date,q.candidate_url),(q.peer_date,q.peer_url)]:
                if date:
                    assert pd.Timestamp(date,tz="UTC")<cutoff(x.season) and url.startswith("https://")
            assert q.candidate_date
            if q.candidate_status=="moved":status="candidate_moved";dep=np.nan
            elif q.peer_status=="departed":
                assert q.peer_date and peerids and q.candidate_status=="same"
                status="documented_departure";dep=high.loc[high.pid.isin(peerids),"opp"].sum()/total
            elif q.peer_status=="retained":
                assert q.peer_date and flags==peerids
                status="documented_retained";dep=0.
            else:status="unknown";dep=np.nan
        records.append(dict(season=x.season,pid=x.pid,high_status=status,documented_high_share=dep,
            high_peer_ids=";".join(sorted(flags)),prior_room_opp=total))
    assert used==set(manual.index)
    v,rec=snap(2025,cutoff(2025))
    features=[]
    for x in cohort.loc[cohort.season.eq(2025),["season","pid","prior_team"]].itertuples():
        f=snapshot_features(rooms[2025],v,x.pid,a.team(x.prior_team))
        features.append(dict(season=x.season,pid=x.pid,**f))
    f=pd.DataFrame(features)
    assert len(f)==int(cohort.season.eq(2025).sum())
    eval25=cohort[cohort.season.eq(2025)].merge(f,on=["season","pid"],validate="one_to_one")
    eval25["vacancy_rb1"]=eval25.high_status.eq("documented_departure")&eval25.rb_rank.eq(1)
    eval25["vacancy_net_positive"]=eval25.vacancy_rb1&eval25.net_context_opp.gt(0)
    eval25["strict_rebound_vacancy"]=eval25.vacancy_net_positive&eval25.rebound_flag
    f25=eval25[eval25.rebound_flag][["season","pid","high_status","departure_high_peer_ids","prior_room_opp"]].copy()
    for x in f25.itertuples():
        ids=set(x.departure_high_peer_ids.split(";")) if x.departure_high_peer_ids else set()
        h=rooms[2025];team=cohort.loc[cohort.season.eq(2025)&cohort.pid.eq(x.pid),"prior_team"].iloc[0]
        share=h.loc[h.team.eq(team)&h.pid.isin(ids),"opp"].sum()/x.prior_room_opp
        records.append(dict(season=2025,pid=x.pid,high_status=x.high_status,
                documented_high_share=share if x.high_status!="unknown" else np.nan,
                high_peer_ids=";".join(sorted(high_peers(h,team,x.pid)[0].pid)),prior_room_opp=x.prior_room_opp))
    evidence=pd.DataFrame(records)
    rebound=cohort[cohort.rebound_flag].merge(evidence,on=["season","pid"],validate="one_to_one")
    assert len(rebound)==33
    # Independent outcome table; feature selection uses only evidence columns.
    summary=dict(experiment="FI-DRAFT-012",status="DESCRIPTIVE_REUSED_SEASONS_NO_PROMOTION",
        source_snapshot_run=50849960133,peer_threshold=THRESH,evaluation_cohort=summarize(cohort),
        rebound_cohort=summarize(rebound),rebound_by_status={k:summarize(g) for k,g in rebound.groupby("high_status")},
        season_2025_snapshot=rec,season_2025_all=summarize(eval25),
        season_2025_status={k:summarize(g) for k,g in eval25.groupby("high_status")},
        season_2025_rules={col:summarize(eval25[eval25[col]]) for col in ["vacancy_rb1","vacancy_net_positive","strict_rebound_vacancy"]},
        season_2025_market_top5=summarize(eval25.nsmallest(5,"adp")))
    # Separate development case: use previous completed season and time-qualified depth;
    # no 2026 scoring data or model training (uses period ending Aug 29).
    v26,rec26=snap(2026,pd.Timestamp("2026-08-30",tz="UTC"))
    case=[]
    for name,team in [("Chuba Hubbard","CAR"),("Chase Brown","CIN")]:
        # resolve using historical 2025 draft archive ID, not mutable team tag or 2026 team outcome
        q=z[z.season.eq(2025)&z.name.eq(name)]
        assert len(q)==1
        pid=q.pid.iloc[0]
        f=snapshot_features(rooms[2026],v26,pid,team)
        case.append(dict(name=name,pid=pid,prior_team=team,**f))
    summary["development_2026_snapshot"]=rec26;summary["development_case"]=case
    summary["limits"]=["All 2020–25 development seasons reused. Older manual evidence selected for fixed 29 rebound candidates before grading, but retrospective, incomplete and not continuously observed. Documented retained means present on source date, not guaranteed season roster. No peer departure from mere absence.",
      "2025 all 21 eligible RBs, timestamped provider depth chart, one evaluation year only. Candidate rank is snapshot ordinal, not actual role. Unmatched peer volume unknown; known elsewhere gives a lower bound, not allocated workload.",
      "Incoming volume uses identified player prior-year opportunities on other teams; no future volume, ignores newcomers without history/rookies and injury status. Net context is descriptive, not guaranteed availability.",
      "No calibrated probability, no independent test or production promotion. 2026 development case excludes outcomes."]
    OUT.mkdir(exist_ok=True)
    evidence.to_csv(OUT/"rebound_evidence_features.csv",index=False)
    rebound.to_csv(OUT/"rebound_evaluation.csv",index=False)
    eval25.to_csv(OUT/"snapshot_2025_evaluation.csv",index=False)
    pd.DataFrame(case).to_csv(OUT/"case_2026.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(clean(summary),indent=2,allow_nan=False)+"\n")
    print("VACANCY_RESULTS",json.dumps(clean(summary)),flush=True)
if __name__=="__main__":main()
