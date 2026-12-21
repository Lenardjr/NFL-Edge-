"""FI-DRAFT-010: prior-season participation, role contraction and rebound.
Same historical universe and target as FI-DRAFT-009; no 2026 outcomes or inputs.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import fi_draft_decisions as d
import fi_draft_misvaluation as m
import fi_season_availability as a
from fi_draft_baseline import clean

OUT=Path("fi_draft_participation")
AUX=Path("fi_season_availability")
AUX_RUN=50343655444
GROUPS={**m.GROUPS,
    "participation":["recent_off_games","recent_mean_off_share","recent_reserve_games",
                      "recent_inactive_games","recent_other_unresolved_games","recent_roster_games",
                      "off_game_drop","off_share_drop","recent_opp_per_off_game","opp_per_off_game_drop"],
    "age":["draft_age"]}
BASE_MODELS=dict(m.MODELS)
MODELS={**BASE_MODELS,
    "participation_analog":("market","recent","role","history","participation"),
    "age_analog":("market","recent","role","history","age"),
    "participation_age_analog":("market","recent","role","history","participation","age")}
PROFILE_CLASSES=("reserve_associated","participation_drop_other","role_contraction","other_or_mixed","unresolved")

def verify_digest(path,receipt):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=receipt["sha256"]:
        raise ValueError(f"Digest mismatch {path}")

def source_evidence(z):
    saved=json.loads(Path(f"data/fi_draft_research/season-availability-run-{AUX_RUN}-1.json").read_text())
    if json.loads((AUX/"summary.json").read_text())!=saved:raise ValueError("Availability manifest mismatch")
    manifest=json.loads((m.OLD/"summary.json").read_text())
    for file in ["master.csv","schedule.csv"]:verify_digest(m.OLD/file,manifest["receipts"][file])
    master=pd.read_csv(m.OLD/"master.csv",low_memory=False)
    schedule=pd.read_csv(m.OLD/"schedule.csv",low_memory=False)
    ids=set(z[z.position.eq("RB")].pid.dropna().astype(str))
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    x=x[x.gsis_id.isin(ids)]
    matched=set(x.gsis_id)
    records=[];weekly_rows=[]
    for receipt in saved["sources"]:
        y=receipt["season"]
        if y not in range(2018,2026):continue
        for kind in ("roster","snap"):
            if receipt[kind]["status"]!="OK":raise ValueError(f"Unavailable {kind} {y}")
            verify_digest(AUX/"raw"/f"{kind}_{y}.csv",receipt[kind])
        games=a.schedule_index(schedule,y)
        r=pd.read_csv(AUX/"raw"/f"roster_{y}.csv",usecols=["season","week","game_type","gsis_id","team","status"],low_memory=False)
        r=r[r.gsis_id.isin(ids)]
        roster,_=a.roster_index(r,y)
        s=pd.read_csv(AUX/"raw"/f"snap_{y}.csv",low_memory=False)
        s=s[s.season.eq(y)&s.game_type.eq("REG")].merge(x,left_on="pfr_player_id",right_on="pfr_id",how="inner",validate="many_to_one")
        s["team"]=s.team.map(a.team)
        for c in ["offense_snaps","defense_snaps","st_snaps","offense_pct"]:
            s[c]=pd.to_numeric(s[c],errors="coerce")
        snap={}
        for (w,pid),q in s.groupby(["week","gsis_id"]):
            if len(q)!=1:
                snap[(int(w),str(pid))]=None;continue
            v=q.iloc[0];vstats=v[["offense_snaps","defense_snaps","st_snaps","offense_pct"]].to_numpy(float)
            if not np.isfinite(vstats).all() or (vstats<0).any() or vstats[3]>1 or games.get((int(w),v.team))!=v.game_id:
                snap[(int(w),str(pid))]=None;continue
            snap[(int(w),str(pid))]=(float(vstats[0]),float(vstats[:3].sum()),float(vstats[3]))
        # Prior individual stats used to establish cross-source conflicts, not to infer injury.
        wp=(m.OLD if y>=2021 else m.EXP/"raw_older")/f"weekly_{y}.csv"
        w=pd.read_csv(wp,usecols=["player_id","season","week","season_type","attempts","carries","targets","fantasy_points_ppr"],low_memory=False)
        w=w[w.season.eq(y)&w.season_type.eq("REG")&w.player_id.isin(ids)]
        assert not w.duplicated(["week","player_id"]).any()
        w["opp"]=w.attempts+w.carries+w.targets
        stats={(int(v.week),str(v.player_id)):(float(v.opp),float(v.fantasy_points_ppr)) for v in w.itertuples()}
        scale=17/16 if y<=2020 else 1.
        for pid in sorted(ids):
            if not any((week,pid) in roster or (week,pid) in stats or (week,pid) in snap for week in range(1,19)):continue
            off=[];reserve=inactive=other=roster_games=conflict=invalid=any_games=0
            has_status=0
            for week in range(1,18 if y<=2020 else 19):
                key=(week,pid);t,status=roster.get(key,(None,None))
                current_game=games.get((week,t))
                corroborated=bool(current_game and any(roster.get((j,pid),(None,None))[0]==t for j in [week-1,week+1]))
                roster_games+=int(corroborated);has_status+=int(corroborated and status is not None)
                rec=snap.get(key)
                bad=key in snap and rec is None
                invalid+=int(bad)
                pos=rec is not None and rec[1]>0
                off_pos=rec is not None and rec[0]>0
                any_games+=int(pos)
                if off_pos:off.append(rec[2])
                scoring=stats.get(key)
                # Only demand offensive snap evidence for positive recorded opportunities; a
                # nonzero PPR with zero opportunity can be return/special teams work.
                positive_opp=scoring is not None and scoring[0]>0
                conflict+=int(positive_opp and not off_pos)
                nonzero_stat=scoring is not None and (scoring[0]>0 or scoring[1]!=0)
                if pos:label="offensive_participation" if off_pos else "other_participation"
                elif bad:label="invalid_snap"
                elif nonzero_stat:label="stat_without_positive_snap"
                elif pid not in matched:label="unmapped_snap_identity"
                elif corroborated and status in {"RES","PUP"}:label="reserve_pup_proxy";reserve+=1
                elif corroborated and status in {"INA","SUS"}:label="inactive_suspension_proxy";inactive+=1
                elif corroborated:label="unresolved_no_positive_snap";other+=1
                else:label="no_corroborated_team_game"
                weekly_rows.append(dict(season=y,pid=pid,week=week,roster_team=t,roster_status=status,
                    scheduled_roster_game=corroborated,snap_valid=rec is not None,offense_snaps=None if rec is None else rec[0],
                    off_share=None if rec is None else rec[2],recorded_opp=None if scoring is None else scoring[0],evidence=label))
            # "Coverage" means sufficient roster evidence and no positive-opp conflicts;
            # a missing snap row remains unresolved even for a covered player.
            available=pid in matched and roster_games>=14 and has_status>=14 and invalid==0 and conflict==0 and len(off)>0
            records.append(dict(season=y,pid=pid,mapped=pid in matched,roster_games=roster_games,
                offensive_games_observed=len(off),all_snap_games_observed=any_games,reserve_games_observed=reserve,
                inactive_games_observed=inactive,other_unresolved_observed=other,positive_opp_snap_conflicts=conflict,
                invalid_snap_rows=invalid,participation_covered=available,
                off_games=len(off)*scale if available else np.nan,
                mean_off_share=float(np.mean(off)) if available else np.nan,
                reserve_games=reserve*scale if available else np.nan,
                inactive_games=inactive*scale if available else np.nan,
                other_unresolved_games=other*scale if available else np.nan))
        print("PARTICIPATION_SOURCE",y,len(records),flush=True)
    p=pd.DataFrame(records)
    assert not p.duplicated(["season","pid"]).any()
    age=master[["gsis_id","birth_date"]].dropna().drop_duplicates()
    age=age[~age.duplicated("gsis_id",False)].rename(columns={"gsis_id":"pid"})
    return p,pd.DataFrame(weekly_rows),age

def add_profiles(b,hist,p,age):
    hi=hist.set_index(["pid","season"]);pi=p.set_index(["pid","season"])
    out=[]
    for x in b.itertuples():
        y=int(x.season);pid=x.pid
        prior=hi.reindex([(pid,y-j) for j in [1,2,3]])
        seen=prior[prior.points.notna()]
        peak_year=int(seen.sort_values("opp",ascending=False,kind="stable").index[0][1]) if len(seen) else None
        recent=pi.reindex([(pid,y-1)]).iloc[0]
        peak=pi.reindex([(pid,peak_year)]).iloc[0]
        rc=bool(recent.participation_covered==True);pc=bool(peak.participation_covered==True)
        q=dict(season=y,player_id=x.player_id,peak_year=peak_year,recent_participation_covered=rc,peak_participation_covered=pc)
        for c in ["off_games","mean_off_share","reserve_games","inactive_games","other_unresolved_games","roster_games"]:
            q["recent_"+c]=recent[c] if rc else np.nan
            q["peak_"+c]=peak[c] if pc else np.nan
        q["recent_opp_per_off_game"]=x.recent_opp/recent.off_games if rc and np.isfinite(x.recent_opp) else np.nan
        q["peak_opp_per_off_game"]=x.peak_opp/peak.off_games if pc and np.isfinite(x.peak_opp) else np.nan
        q["off_game_drop"]=q["peak_off_games"]-q["recent_off_games"]
        q["off_share_drop"]=q["peak_mean_off_share"]-q["recent_mean_off_share"]
        q["opp_per_off_game_drop"]=q["peak_opp_per_off_game"]-q["recent_opp_per_off_game"]
        # Diagnostics only for prior rebound flag; no clinical conclusion.
        if not x.rebound_flag:q["profile"]="not_rebound"
        elif not(rc and pc) or peak_year is None or peak_year>=y-1:q["profile"]="unresolved"
        elif q["off_game_drop"]>=3 and q["recent_reserve_games"]>=3:q["profile"]="reserve_associated"
        elif q["off_game_drop"]>=3:q["profile"]="participation_drop_other"
        elif q["off_game_drop"]<3 and (q["off_share_drop"]>=.15 or q["opp_per_off_game_drop"]>=.20*q["peak_opp_per_off_game"]):
            q["profile"]="role_contraction"
        else:q["profile"]="other_or_mixed"
        out.append(q)
    j=b.merge(pd.DataFrame(out),on=["season","player_id"],validate="one_to_one").merge(age,on="pid",how="left",validate="many_to_one")
    j["draft_age"]=(pd.to_datetime(j.season.astype(str)+"-08-01")-pd.to_datetime(j.birth_date,errors="coerce")).dt.days/365.2425
    j.loc[~j.draft_age.between(18,45),"draft_age"]=np.nan
    return j

def evaluate_profiles(j):
    eligible=j[j.season.isin(m.EVAL)&j.adp.between(m.ADP_MIN,m.ADP_MAX)&j.recent_points.notna()].copy()
    res=[]
    for profile,q in eligible.groupby("profile"):
        g=q[q.actual.notna()]
        res.append(dict(profile=profile,slots=len(q),resolved=len(g),hits=int(g.event.sum()),
            hit_rate=g.event.mean(),mean_surplus=(g.actual-g.market).mean(),volume_hits=int(g.volume_event.sum())))
    return res,eligible

def check_invariance(b,hist,p,age):
    for y in [2020,2023,2025]:
        sub=b[b.season.eq(y)]
        changed=p.copy()
        mask=changed.season.eq(y)
        changed.loc[mask,["off_games","mean_off_share","reserve_games","inactive_games","other_unresolved_games","roster_games"]]=999
        fields=list(dict.fromkeys([*GROUPS["participation"],"profile","draft_age"]))
        pd.testing.assert_frame_equal(add_profiles(sub,hist,p,age)[fields],add_profiles(sub,hist,changed,age)[fields])

def main():
    z=d.verified_inputs();hist=m.read_weekly();b=m.assemble(z,hist)
    p,weekly,age=source_evidence(z)
    j=add_profiles(b,hist,p,age)
    check_invariance(b,hist,p,age)
    profiles,eligible=evaluate_profiles(j)
    # Use identical prior study ranking/evaluation machinery; all rows remain in
    # same market/role/three-year controls, missing participation features flagged.
    m.GROUPS=GROUPS;m.MODELS=MODELS
    pred,coverage=m.predict(j)
    s,watch=m.summarize(pred,coverage)
    s["experiment"]="FI-DRAFT-010"
    s["source_availability_run"]=AUX_RUN
    s["profile_outcomes"]=clean(profiles)
    s["participation_coverage"]=clean(dict(eligible=len(eligible),resolved=int(eligible.actual.notna().sum()),
       recent=int(eligible.recent_participation_covered.sum()),recent_and_peak=int((eligible.recent_participation_covered&eligible.peak_participation_covered).sum()),
       rebound_flags=int(eligible.rebound_flag.sum()),rebound_recent_and_peak=int((eligible.rebound_flag&eligible.recent_participation_covered&eligible.peak_participation_covered).sum()),
       age=int(eligible.draft_age.notna().sum())))
    s["limits"]+=["Roster reserve/PUP and inactive/suspension statuses are schedule/adjacent-roster corroborated proxies, not injury diagnoses, and no-snap unresolved is not zero.",
        "Positive offensive games/share are observations, not guaranteed full participation coverage. Require 14 corroborated roster game weeks, unique snap identity, no invalid snap rows or positive-opportunity conflicts.",
        "Snap archive 2018–25 only; prior peak can precede coverage. The 2018 training rows have missing prior-season snap features. Age calculated as of Aug 1 from birth date only.",
        "Profile classification threshold fixed before grading; descriptive small groups, not causal. All models evaluated with same candidate set and training seasons as 009. No production promotion."]
    # Explicit 2025 pre-2026 source metrics for user development case, no 2026 label.
    cols=["pid","season","offensive_games_observed","mean_off_share","reserve_games_observed","other_unresolved_observed","participation_covered"]
    cases=z[z.name.isin(["Chuba Hubbard","Chase Brown"])][["pid","name"]].dropna().drop_duplicates()
    case=p[p.season.isin([2024,2025])].merge(cases,on="pid")[["name",*cols]]
    s["development_case_prior_only"]=clean(case.to_dict("records"))
    OUT.mkdir(exist_ok=True)
    p.to_csv(OUT/"participation_seasons.csv",index=False);weekly.to_csv(OUT/"participation_weeks.csv",index=False)
    j.to_csv(OUT/"player_profiles.csv",index=False);pred.to_csv(OUT/"predictions.csv",index=False);watch.to_csv(OUT/"watchlists.csv",index=False)
    (OUT/"summary.json").write_text(json.dumps(s,indent=2,allow_nan=False)+"\n")
    print("PARTICIPATION_SOURCE_AND_OUTCOME_INVARIANCE_PASS",flush=True)
    print("PARTICIPATION_RESULTS",json.dumps(s),flush=True)
if __name__=="__main__":main()
