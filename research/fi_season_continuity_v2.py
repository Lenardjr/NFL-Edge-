"""FI-SEASON-003 revision 2: repair documented historical injury schema.

Reuse exact captured bytes from revision 1, no new fetch, no new decisions.
Audit timestamp eligibility separately from retrospective outcome scoring.
"""
import hashlib
import json
import shutil
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_continuity as c

INPUT=Path("fi_season_continuity_input")
MANIFEST=Path("data/fi_draft_research/season-continuity-run-50345882711-1.json")
OUT=Path("fi_season_continuity_v2")
RAW=OUT/"raw"
ORIGINAL_INDEX=c.injury_index

def capture_archived(y):
    prior=json.loads(MANIFEST.read_text())
    if prior!=json.loads((INPUT/"summary.json").read_text()):raise ValueError("Revision 1 manifest mismatch")
    rec=next(x["injury"] for x in prior["source_audit"] if x["season"]==y).copy()
    source=INPUT/"raw"/f"injuries_{y}.csv"
    if hashlib.sha256(source.read_bytes()).hexdigest()!=rec["sha256"]:raise ValueError("Injury archive hash mismatch")
    shutil.copyfile(source,RAW/source.name)
    rec.pop("audit",None);rec.pop("error",None)
    rec.update(status="OK",reused_capture=True)
    return y,rec

def injury_index(raw,y):
    g=raw.copy()
    if "game_type" not in g and "season_type" not in g:raise ValueError("No type field")
    if "game_type" in g and "season_type" in g and not g.game_type.eq("REG").eq(g.season_type.eq("REG")).all():
        raise ValueError("Conflicting regular season labels")
    if "season_type" not in g:g["season_type"]=np.where(g.game_type.eq("REG"),"REG","POST")
    idx,diag=ORIGINAL_INDEX(g,y)
    diag["schema_regular_field"]="season_type" if "season_type" in raw else "game_type"
    return idx,diag

def kickoff_index(schedule,y):
    g=schedule[schedule.season.eq(y)&schedule.game_type.eq("REG")&schedule.week.le(c.s.WEEKS)].copy()
    dt=pd.to_datetime(g.gameday.astype(str)+" "+g.gametime.astype(str),format="%Y-%m-%d %H:%M",errors="coerce")
    if dt.isna().any():raise ValueError("Kickoff timestamp missing")
    g["kickoff"]=dt.dt.tz_localize("America/New_York",ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
    if g.kickoff.isna().any():raise ValueError("Invalid kickoff time")
    kickoff={}
    for r in g.itertuples():
        for t in [c.a.team(r.home_team),c.a.team(r.away_team)]:
            key=(int(r.week),t)
            if key in kickoff:raise ValueError("Duplicate team kickoff")
            kickoff[key]=r.kickoff
    return kickoff,g.groupby("week").kickoff.min().to_dict()

def timestamp_audit(raw,y,schedule):
    if "date_modified" not in raw:return dict(season=y,status="BLOCKED_NO_TIMESTAMP")
    # Only actual explicit UTC timestamps; no inferred publication time.
    field="season_type" if "season_type" in raw else "game_type"
    g=raw[raw.season.eq(y)&raw[field].eq("REG")&raw.week.le(c.s.WEEKS)&raw.gsis_id.notna()].copy()
    g["team"]=g.team.map(c.a.team);g["status"]=g.report_status.fillna("").astype(str).str.strip().str.lower()
    g["modified"]=pd.to_datetime(g.date_modified.where(g.date_modified.astype(str).str.endswith("Z")),utc=True,errors="coerce")
    kickoff,first=kickoff_index(schedule,y)
    rows=[];ambiguous=0
    for (w,p),h in g.groupby(["week","gsis_id"]):
        if len(set(h.team))!=1 or len(set(h.status))!=1 or h.modified.isna().any():
            ambiguous+=1;continue
        t=h.team.iloc[0];st=h.status.iloc[0];k=kickoff.get((int(w),t))
        if k is None:continue
        dt=h.modified.max()
        rows.append((w,p,t,st,dt,k,first[int(w)],dt<k-pd.Timedelta(minutes=15),dt<first[int(w)]-pd.Timedelta(minutes=15)))
    z=pd.DataFrame(rows,columns=["week","pid","team","status","modified","player_kickoff","week_first_kickoff","before_own","before_week"])
    z.to_csv(OUT/f"timestamp_audit_{y}.csv",index=False)
    out=z[z.status.eq("out")]
    return dict(season=y,status="TIMESTAMP_AUDITED",raw_rows=len(g),unambiguous_joined=len(z),ambiguous_or_invalid=ambiguous,
        before_own_kickoff=int(z.before_own.sum()),before_first_weekly_kickoff=int(z.before_week.sum()),
        out_rows=len(out),out_before_own=int(out.before_own.sum()),out_before_week=int(out.before_week.sum()),
        limits="Retrospective modified time, not independently verified publication timestamp; no forecast uses these timestamps.")

def main():
    c.OUT=OUT;c.RAW=RAW;c.capture_injury=capture_archived;c.injury_index=injury_index
    c.main()
    report=json.loads((OUT/"summary.json").read_text())
    prior=json.loads(MANIFEST.read_text())
    # Every non-injury tier must remain byte-equivalent in numerical result
    # (within tolerance) on exactly the same roster and contrast keys.
    checked={}
    for tier in ("recorded","corroborated","status_sensitivity","continuity_bye"):
        t=pd.read_csv(OUT/f"{tier}_weeks.csv");p=pd.read_csv(OUT/f"{tier}_paired.csv")
        for df,name,key,cols in [(t,"weeks",c.a.KEY,["actual","missing","move"]),(p,"paired",c.a.PAIR,["delta","changed"])]:
            old=pd.read_csv(INPUT/f"{tier}_{name}.csv")
            q=df.merge(old,on=key,validate="one_to_one",suffixes=("_new","_old"))
            if len(q)!=len(old) or len(q)!=len(df):raise ValueError("Revision replication keys")
            for col in cols:
                if not np.allclose(q[col+"_new"],q[col+"_old"],equal_nan=True,atol=1e-8):raise ValueError("Revision replication value")
        checked[tier]=dict(weekly_states=len(t),paired_contrasts=len(p))
    schedule=pd.read_csv(c.s.d.OLD/"schedule.csv",low_memory=False)
    report["revision"]="schema_compat_v2"
    report["revision_1_run"]=50345882711
    report["noninjury_revision_replication"]=checked
    report["timestamp_audit"]=[timestamp_audit(pd.read_csv(RAW/f"injuries_{y}.csv",low_memory=False),y,schedule) for y in range(2018,2026)]
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("TIMESTAMP_AUDIT",json.dumps(report["timestamp_audit"]),flush=True)

if __name__=="__main__":main()
