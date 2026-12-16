"""FI-AVAIL-003: observed participation audit + prospective injury capture.

Retrospective injuries/rosters are descriptive ONLY. Absence of a scoring or
snap row is never classified as proven absence. Future snapshots use actual
download completion UTC, not a guessed historical publication time.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request,urlopen

import numpy as np
import pandas as pd

import fi_pregame_replication as rep

URL=rep.URL


def crosswalk(master):
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    return x


def attach_snaps(candidates,snaps,master,season):
    s=snaps[snaps.season.eq(season)&snaps.game_type.eq("REG")&snaps.week.le(14)].copy()
    x=crosswalk(master)
    s=s.merge(x,left_on="pfr_player_id",right_on="pfr_id",how="left",validate="many_to_one")
    mapped=s[s.gsis_id.notna()].copy()
    duplicate=mapped.duplicated(["week","gsis_id"],False)
    ambiguous=set(zip(mapped.loc[duplicate,"week"],mapped.loc[duplicate,"gsis_id"]))
    clean=mapped[~duplicate].copy()
    count_cols=["offense_snaps","defense_snaps","st_snaps"]
    for col in count_cols:
        clean[col]=pd.to_numeric(clean[col],errors="coerce")
    z=candidates.merge(clean[["week","gsis_id","team","game_id",*count_cols]].rename(columns={"gsis_id":"pid","team":"snap_team"}),
                       on=["week","pid"],how="left",validate="one_to_one")
    z["mapped_identity"]=z.pid.isin(x.gsis_id)
    z["ambiguous_snap_key"]=[(w,p) in ambiguous for w,p in zip(z.week,z.pid)]
    valid=z[count_cols].notna().all(axis=1)&z[count_cols].ge(0).all(axis=1)
    z["participation"]="unresolved_no_matched_snap"
    z.loc[~z.mapped_identity,"participation"]="unresolved_identity"
    z.loc[z.ambiguous_snap_key,"participation"]="unresolved_ambiguous_snap"
    z.loc[z.game_id.notna()&~valid,"participation"]="unresolved_invalid_snap"
    z.loc[valid&z[count_cols].sum(axis=1).eq(0),"participation"]="matched_zero_snap"
    z.loc[valid&z.offense_snaps.eq(0)&(z.defense_snaps+z.st_snaps).gt(0),"participation"]="nonoffense_snaps"
    z.loc[valid&z.offense_snaps.gt(0),"participation"]="offensive_snaps"
    audit=dict(snap_rows=len(s),mapped_rows=len(mapped),ambiguous_rows=int(duplicate.sum()),
               candidate_identity_mapped=int(z.mapped_identity.sum()),candidate_snap_match=int(valid.sum()),
               snap_team_mismatch=int((z.snap_team.notna()&z.snap_team.ne(z.team)).sum()))
    return z,audit


def attach_status(z,source,kind):
    key=["week","team","gsis_id"]
    col="report_status" if kind=="injury" else "status"
    if not set(key+[col]).issubset(source.columns):
        raise ValueError(f"Missing {kind} join schema")
    a=source[key+[col]].dropna(subset=key).copy()
    a[col]=a[col].fillna("listed_no_status").astype(str).str.strip()
    # Repeated identical status rows are harmless; conflicting values are not resolved by sorting.
    a=a.drop_duplicates()
    conflict=a.duplicated(key,False)
    conflicts=a.loc[conflict,key].drop_duplicates().assign(**{col:"conflicting_status"})
    a=pd.concat([a[~conflict],conflicts],ignore_index=True)
    out=z.merge(a.rename(columns={"gsis_id":"pid",col:kind+"_status"}),on=["week","team","pid"],how="left",validate="one_to_one")
    out[kind+"_status"]=out[kind+"_status"].fillna("not_listed")
    return out,{"rows":len(source),"conflict_keys":len(conflicts),"timestamp_columns":[c for c in source if any(s in c.lower() for s in ["date_modified","updated_at","timestamp","published","report_date","modified"])]}


def describe(z):
    result=[]
    for (recorded,status),g in z.groupby(["recorded","participation"]):
        result.append(dict(recorded=int(recorded),participation=status,n=len(g)))
    injury=[]
    for status,g in z.groupby("injury_status"):
        injury.append(dict(status=status,n=len(g),recorded=int(g.recorded.sum()),
                           offensive=int(g.participation.eq("offensive_snaps").sum()),
                           unresolved=int(g.participation.str.startswith("unresolved").sum()),
                           mean_recorded_score=float(g.actual.mean())))
    roster=[]
    for status,g in z[z.recorded.eq(0)].groupby("roster_status"):
        roster.append(dict(status=status,n=len(g),offensive=int(g.participation.eq("offensive_snaps").sum()),
                           unresolved=int(g.participation.str.startswith("unresolved").sum())))
    return dict(n=len(z),missing_record=int(z.recorded.eq(0).sum()),
                participation=result,injury_descriptive=injury,missing_record_roster=roster)


def retrieve_now(relative,out):
    # Capture timestamp after complete body received; request start alone is insufficient.
    started=datetime.now(timezone.utc)
    with urlopen(Request(URL+relative,headers={"User-Agent":"NFL-Edge-FI-capture"}),timeout=120) as r:
        data=r.read()
    received=datetime.now(timezone.utc)
    out.write_bytes(data)
    return dict(url=URL+relative,started_at=started.isoformat(),received_at=received.isoformat(),
                sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))


def upcoming_rows(schedule,injuries,received,horizon_days=8):
    observed=pd.Timestamp(received)
    if observed.tzinfo is None:raise ValueError("Observation requires timezone")
    observed=observed.tz_convert("UTC")
    s=schedule[schedule.game_type.eq("REG")].copy()
    raw=s.gameday.astype(str)+" "+s.gametime.astype(str)
    times=pd.to_datetime(raw,format="%Y-%m-%d %H:%M",errors="coerce")
    s["kickoff_utc"]=times.dt.tz_localize("America/New_York",ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
    # Conservative 15-minute lead and require no posted game score.
    s=s[s.kickoff_utc.gt(observed+pd.Timedelta(minutes=15))&
        s.kickoff_utc.le(observed+pd.Timedelta(days=horizon_days))&
        s.home_score.isna()&s.away_score.isna()]
    teams=pd.concat([s[["season","week","game_id","kickoff_utc","home_team"]].rename(columns={"home_team":"team"}),
                     s[["season","week","game_id","kickoff_utc","away_team"]].rename(columns={"away_team":"team"})],ignore_index=True)
    keys=["season","week","team"]
    if teams.duplicated(keys).any():raise ValueError("Ambiguous schedule join")
    i=injuries[injuries.season_type.eq("REG")&injuries.gsis_id.notna()].copy()
    fields=["season","week","team","gsis_id","position","report_status","practice_status"]
    i=i[fields].drop_duplicates()
    i["conflicting_player_rows"]=i.duplicated(keys+["gsis_id"],False)
    z=i.merge(teams,on=keys,how="inner",validate="many_to_one")
    z["observed_at_utc"]=observed.isoformat()
    z["eligible_pregame_observation"]=~z.conflicting_player_rows
    assert z.kickoff_utc.gt(observed+pd.Timedelta(minutes=15)).all()
    return z,s


def capture(root):
    out=root/"capture";out.mkdir(parents=True,exist_ok=True)
    sp=out/"schedule.csv";ip=out/"injuries_2026.csv"
    s=retrieve_now("schedules/games.csv",sp)
    i=retrieve_now("injuries/injuries_2026.csv",ip)
    z,g=upcoming_rows(pd.read_csv(sp,low_memory=False),pd.read_csv(ip,low_memory=False),i["received_at"])
    z.to_csv(out/"pregame_injury_observations.csv",index=False)
    report=dict(schedule=s,injuries=i,upcoming_games=len(g),upcoming_weeks=sorted(g.week.unique().tolist()),
                observed_rows=len(z),join_eligible_rows=int(z.eligible_pregame_observation.sum()),
                conflicting_rows=int(z.conflicting_player_rows.sum()),
                game_team_coverage=int(z[["game_id","team"]].drop_duplicates().shape[0]),
                status_counts=z.report_status.fillna("listed_no_game_status").value_counts().to_dict(),
                limitations=["download receipt timestamp, not first publication timestamp",
                  "future scheduled kickoff using captured schedule; schedule may change",
                  "injury feed, not official game-day inactive list; unlisted players unknown",
                  "conflicting player rows not usable; research only"])
    (out/"capture_manifest.json").write_text(json.dumps(report,indent=2))
    return report


def run(root=Path("fi_participation")):
    root.mkdir(exist_ok=True);raw=root/"raw";raw.mkdir(exist_ok=True)
    capture_report=capture(root)
    print("CAPTURE_REPORT",json.dumps(capture_report),flush=True)
    sp=rep.download(raw,"schedule.csv","schedules/games.csv")
    schedule=pd.read_csv(sp,low_memory=False)
    mp=rep.download(raw,"players_master.csv","players/players.csv")
    master=pd.read_csv(mp,low_memory=False)
    frames=[];audits=[]
    for season in [2025,2026]:
        c,diag=rep.load_season(raw,season,schedule)
        if c is None:raise ValueError(f"No matched candidates {season}: {diag}")
        c=c[c.week.ge(8)].copy()
        paths={}
        for key,relative in [("snaps",f"snap_counts/snap_counts_{season}.csv"),
                             ("injuries",f"injuries/injuries_{season}.csv"),
                             ("rosters",f"weekly_rosters/roster_weekly_{season}.csv")]:
            paths[key]=rep.download(raw,f"{key}_{season}.csv",relative)
        snap=pd.read_csv(paths["snaps"],low_memory=False)
        injury=pd.read_csv(paths["injuries"],low_memory=False)
        injury=injury[injury.season.eq(season)&injury.season_type.eq("REG")]
        roster=pd.read_csv(paths["rosters"],low_memory=False)
        roster=roster[roster.season.eq(season)&roster.game_type.eq("REG")]
        z,sa=attach_snaps(c,snap,master,season)
        z,ia=attach_status(z,injury,"injury")
        z,ra=attach_status(z,roster,"roster")
        audits.append(dict(season=season,snap_audit=sa,injury_audit=ia,roster_audit=ra,
                           hashes={k:rep.digest(v) for k,v in paths.items()},**describe(z)))
        frames.append(z)
    full=pd.concat(frames,ignore_index=True)
    report=dict(experiment="FI-AVAIL-003",version="0.6.7",seasons=audits,pooled=describe(full),
                player_master_sha256=rep.digest(mp),schedule_sha256=rep.digest(sp),capture=capture_report,
                limitations=["snap counts establish recorded participation, not medical availability",
                   "missing matched snap record is unresolved, never labelled DNP",
                   "current historical master crosswalk; ambiguous keys quarantined",
                   "historical injury and roster statuses not point-in-time predictors",
                   "no official game-day inactive list linked yet",
                   "prospective capture is a timestamped observation, not verified official first release",
                   "previous synthetic scoring proxy remains unchanged; no production model promotion"])
    full.to_csv(root/"participation_candidates.csv",index=False)
    (root/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("PARTICIPATION_REPORT",json.dumps(report,allow_nan=False),flush=True)


if __name__=="__main__":
    run()
