"""FI-BENCH-001: capture anonymous ESPN weekly projections; grade frozen pairs.

No account access. ESPN's publicly accessible JSON endpoint is undocumented;
fail closed on schema, exact weekly source, identity, scoring or timing issues.
"""
import argparse
import hashlib
import json
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urlparse
from urllib.request import Request,urlopen
import numpy as np
import pandas as pd

import fi_participation_audit as pa

ORIGINAL=Path("data/fi_forward_archive/run-49717840349-1.json")
SCORE={"3":.04,"4":4,"19":2,"20":-2,"24":.1,"25":6,"26":2,
       "42":.1,"43":6,"44":2,"53":1,"72":-2,"101":6,"102":6}
ACTUAL_SCORE={"passing_yards":.04,"passing_tds":4,"passing_interceptions":-2,
    "passing_2pt_conversions":2,"rushing_yards":.1,"rushing_tds":6,
    "rushing_2pt_conversions":2,"receiving_yards":.1,"receiving_tds":6,
    "receiving_2pt_conversions":2,"receptions":1,"fumbles_lost_total":-2,
    "special_teams_tds":6}
POS={1:"QB",2:"RB",3:"WR",4:"TE"}
TEAM={1:"ATL",2:"BUF",3:"CHI",4:"CIN",5:"CLE",6:"DAL",7:"DEN",
      8:"DET",9:"GB",10:"TEN",11:"IND",12:"KC",13:"LV",14:"LA",
      15:"MIA",16:"MIN",17:"NE",18:"NO",19:"NYG",20:"NYJ",21:"PHI",
      22:"ARI",23:"PIT",24:"LAC",25:"SF",26:"SEA",27:"TB",28:"WAS",
      29:"CAR",30:"JAX",33:"BAL",34:"HOU"}
TIME_WINDOW=pd.Timedelta(minutes=60)
LEAD=pd.Timedelta(minutes=15)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(x):
    v=pd.Timestamp(x)
    if v.tzinfo is None or pd.isna(v):raise ValueError("Timestamp timezone required")
    return v.tz_convert("UTC")


def id_map(master):
    x=master[["gsis_id","espn_id"]].dropna().copy()
    x["espn_id"]=pd.to_numeric(x.espn_id,errors="coerce")
    x=x[x.espn_id.notna()&x.espn_id.mod(1).eq(0)]
    x.espn_id=x.espn_id.astype("int64")
    x=x.drop_duplicates()
    x=x[~x.duplicated("espn_id",False)&~x.duplicated("gsis_id",False)]
    return dict(zip(x.gsis_id,x.espn_id))


def fetch_espn(season,week,out):
    endpoint=f"https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/players"
    url=endpoint+"?"+urlencode({"scoringPeriodId":week,"view":"kona_player_info"})
    stats_key=f"11{season}{week}"
    filt={"players":{"limit":1600,"filterSlotIds":{"value":[0,2,4,6,23]},
         "sortAppliedStatTotal":{"sortAsc":False,"sortPriority":1,"value":stats_key},
         "filterStatsForTopScoringPeriodIds":{"value":1,"additionalValue":[stats_key]}}}
    headers={"User-Agent":"NFL-Edge-FI research benchmark","Accept":"application/json",
             "X-Fantasy-Filter":json.dumps(filt,separators=(",",":"))}
    started=datetime.now(timezone.utc)
    with urlopen(Request(url,headers=headers),timeout=50) as r:
        raw=r.read(80_000_001);resolved=r.geturl()
    received=datetime.now(timezone.utc)
    if urlparse(resolved).hostname not in ("lm-api-reads.fantasy.espn.com","fantasy.espn.com"):
        raise ValueError("Unexpected ESPN endpoint host")
    if len(raw)>80_000_000:raise ValueError("Response exceeds limit")
    out.write_bytes(raw)
    receipt=dict(url=url,resolved_url=resolved,request_filter=filt,started_at=started.isoformat(),
                 received_at=received.isoformat(),sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
    return json.loads(raw),receipt


def parse_players(payload):
    rows=payload if isinstance(payload,list) else payload.get("players") if isinstance(payload,dict) else None
    if not isinstance(rows,list):raise ValueError("Unexpected ESPN player payload")
    result={};duplicate=set()
    for row in rows:
        if not isinstance(row,dict):continue
        p=row.get("player",row)
        if not isinstance(p,dict) or "id" not in p:continue
        try:i=int(p["id"])
        except (TypeError,ValueError):continue
        if i in result:duplicate.add(i)
        result[i]=p
    return {k:v for k,v in result.items() if k not in duplicate},len(rows),len(duplicate)


def weekly_stats(p,season,week):
    rows=[s for s in p.get("stats",[]) if s.get("seasonId")==season and
          s.get("scoringPeriodId")==week and s.get("statSourceId")==1 and s.get("statSplitTypeId")==1]
    if len(rows)!=1:return None,"missing_or_ambiguous_weekly_projection"
    s=rows[0];vals=s.get("stats")
    if not isinstance(vals,dict) or not vals:return None,"missing_raw_stat_projection"
    vals={str(k):v for k,v in vals.items()}
    # Require actual scoring fields, not projected ranking or actual stat-only rows.
    if not set(vals)&{"3","4","24","25","42","43","53"}:return None,"missing_scoring_fields"
    if any(not isinstance(vals[k],(int,float)) or isinstance(vals[k],bool) or not np.isfinite(vals[k])
           for k in SCORE if k in vals):return None,"invalid_raw_stat_projection"
    used={k:float(vals[k]) for k in SCORE if k in vals}
    projected=sum(SCORE[k]*v for k,v in used.items())
    reported=s.get("appliedTotal")
    if not isinstance(reported,(int,float)) or not np.isfinite(reported):reported=None
    return dict(espn_ppr=float(projected),espn_reported_total=reported,scoring_stats=used,
                reported_matches_rescore=bool(reported is not None and abs(projected-reported)<=.25),
                stat_id=s.get("id"),missing_scoring_fields=sorted(set(SCORE)-set(used))),"matched"


def match(archive,master,payload,receipt):
    frozen=utc(archive["manifest"]["frozen_at_utc"]);received=utc(receipt["received_at"])
    players,n,duplicates=parse_players(payload);mapping=id_map(master)
    rows=[]
    for c in archive["candidates"]:
        r={k:c[k] for k in ("season","week","game_id","kickoff_utc","pid","team","position","baseline",
                            "component","frozen_projection","decision_projection")}
        r.update(fi_frozen_at=frozen.isoformat(),espn_received_at=received.isoformat(),status="unmatched")
        if received>utc(c["kickoff_utc"])-LEAD or abs(received-frozen)>TIME_WINDOW:
            r["status"]="outside_matched_capture_window"
        elif c["pid"] not in mapping:r["status"]="unmapped_espn_identity"
        else:
            eid=int(mapping[c["pid"]]);r["espn_id"]=eid
            p=players.get(eid)
            if p is None:r["status"]="espn_player_not_returned"
            elif TEAM.get(p.get("proTeamId"))!=c["team"] or POS.get(p.get("defaultPositionId"))!=c["position"]:
                r["status"]="team_or_position_mismatch"
            else:
                r["espn_name"]=p.get("fullName")
                val,status=weekly_stats(p,c["season"],c["week"])
                r["status"]=status
                if val is not None:r.update(val)
        rows.append(r)
    return rows,dict(returned_players=n,duplicate_espn_ids=duplicates,
                     mapped_master_ids=len(mapping),capture_difference_minutes=float(abs(received-frozen).total_seconds()/60))


def capture(original,root):
    root.mkdir(parents=True,exist_ok=True)
    archive=json.loads(original.read_text())
    seasons=set(c["season"] for c in archive["candidates"])
    weeks=set(c["week"] for c in archive["candidates"])
    if len(seasons)!=1 or len(weeks)!=1:raise ValueError("Single season/week archive required")
    season=seasons.pop();week=weeks.pop()
    mpath=root/"players_master.csv"
    master_receipt=pa.retrieve_now("players/players.csv",mpath)
    master=pd.read_csv(mpath,low_memory=False)
    payload,receipt=fetch_espn(season,week,root/"espn_raw.json")
    rows,diag=match(archive,master,payload,receipt)
    matched=[r for r in rows if r["status"]=="matched"]
    statuses=pd.Series([r["status"] for r in rows]).value_counts().to_dict()
    by_pos={}
    for pos in POS.values():
        pool=[r for r in rows if r["position"]==pos];m=[r for r in pool if r["status"]=="matched"]
        by_pos[pos]={"eligible":len(pool),"matched":len(m)}
    report=dict(experiment="FI-BENCH-001",version="0.6.9",season=season,week=week,
        fi_archive=str(original),fi_archive_sha256=sha(original),fi_frozen_at=archive["manifest"]["frozen_at_utc"],
        source=receipt,master=master_receipt,diagnostics=diag,eligible=len(rows),matched=len(matched),
        status_counts=statuses,by_position=by_pos,reported_total_agrees=sum(r["reported_matches_rescore"] for r in matched),
        limitations=["anonymous ESPN endpoint; not officially documented",
           "raw weekly projected stats rescored to fixed PPR; not necessarily official displayed fantasy score",
           "sparse projection stat fields treated as zero only when a nonempty scoring projection exists",
           "fixed team/position and two-way ID match; no name guessing",
           "within 60 minutes of FI capture and more than 15 minutes before kickoff",
           "no actual outcomes graded before completion; research branch only"])
    out=dict(manifest=report,players=rows)
    (root/"benchmark_archive.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("BENCHMARK_SUMMARY",json.dumps(report,allow_nan=False),flush=True)
    if not matched:raise ValueError("No eligible matched ESPN projections")


def pair_metrics(rows,field):
    result=[]
    for label,g in [*list(rows.groupby("position")),("FLEX",rows[rows.position.ne("QB")])]:
        g=g.reset_index(drop=True);a=g[field].to_numpy();b=g.baseline.to_numpy()
        i,j=np.triu_indices(len(g),1)
        keep=(abs(b[i]-b[j])<=5)&(a[i]!=a[j])
        i,j=i[keep],j[keep]
        if not len(i):continue
        for m in ("baseline","component","decision_projection","espn_ppr"):
            pred=g[m].to_numpy();diff=pred[i]-pred[j];actual=a[i]-a[j]
            score=np.where(diff==0,.5,(diff*actual>0).astype(float))
            result.append(dict(group=label,model=m,n=len(i),accuracy=float(score.mean()),
                               mean_regret=float(((1-score)*abs(actual)).mean())))
    return result


def grade_data(benchmark,original,schedule,players,asof):
    if benchmark["manifest"]["fi_archive_sha256"]!=sha(original):raise ValueError("Original FI archive hash mismatch")
    original_rows={(c["game_id"],c["pid"]):c for c in json.loads(original.read_text())["candidates"]}
    candidates=pd.DataFrame(benchmark["players"])
    for r in candidates.to_dict("records"):
        c=original_rows.get((r["game_id"],r["pid"]))
        if c is None or any(r[k]!=c[k] for k in ["season","week","team","position","decision_projection","baseline","component"]):
            raise ValueError("Frozen forecast altered")
        if r["status"]=="matched" and (utc(r["espn_received_at"])>utc(r["kickoff_utc"])-LEAD or
               abs(utc(r["espn_received_at"])-utc(r["fi_frozen_at"]))>TIME_WINDOW):
            raise ValueError("Invalid benchmark timing")
    # Scores on schedule are completion proxies; add conservative 24h wait.
    complete=schedule[schedule.home_score.notna()&schedule.away_score.notna()]["game_id"]
    rows=candidates[candidates.status.eq("matched")].copy()
    rows=rows[rows.game_id.isin(complete)&rows.kickoff_utc.map(lambda v:utc(v)+pd.Timedelta(hours=24)<=asof)]
    p=players[players.player_id.notna()].copy()
    p=p[p.game_id.isin(rows.game_id)]
    if p.duplicated(["game_id","player_id"]).any():raise ValueError("Duplicate outcome identity")
    if not set(ACTUAL_SCORE).issubset(p):raise ValueError("Missing common scoring fields")
    p["score_common"]=sum(pd.to_numeric(p[k],errors="coerce")*v for k,v in ACTUAL_SCORE.items())
    q=rows.merge(p[["game_id","player_id","team","fantasy_points_ppr","score_common"]].rename(columns={"player_id":"pid","team":"actual_team"}),
                 on=["game_id","pid"],how="left",validate="one_to_one")
    actual=q[q.actual_team.eq(q.team)&q.fantasy_points_ppr.notna()&q.score_common.notna()].copy()
    results=[]
    for field in ["fantasy_points_ppr","score_common"]:
        for pos,g in [("ALL",actual),*list(actual.groupby("position"))]:
            if not len(g):continue
            for m in ("baseline","component","decision_projection","espn_ppr"):
                e=g[m]-g[field]
                results.append(dict(target=field,position=pos,model=m,n=len(g),
                                    mae=float(e.abs().mean()),rmse=float(np.sqrt((e**2).mean())),bias=float(e.mean())))
    return dict(status="GRADED_RECORDED_ONLY" if len(actual) else "PENDING_OR_NO_RECORDED_OUTCOMES",
                matched_forecasts=int(candidates.status.eq("matched").sum()),completed_eligible=len(q),
                resolved_outcomes=len(actual),unresolved_completed=len(q)-len(actual),
                results=results,pair_decisions=pair_metrics(actual,"score_common") if len(actual) else [],
                limitations=["recorded outcomes only for primary benchmark; no missing-score zero imputation",
                             "published nflverse PPR and common raw-component score reported separately",
                             "close same-position or skill-flex pairs overlap; not actual matchup wins"])


def grade(original,benchmark_path,root):
    root.mkdir(parents=True,exist_ok=True)
    b=json.loads(benchmark_path.read_text());season=b["manifest"]["season"]
    s=root/"grade_schedule.csv";p=root/"grade_players.csv"
    rs=pa.retrieve_now("schedules/games.csv",s)
    rp=pa.retrieve_now(f"stats_player/stats_player_week_{season}.csv",p)
    asof=utc(rp["received_at"])
    result=grade_data(b,original,pd.read_csv(s,low_memory=False),pd.read_csv(p,low_memory=False),asof)
    result.update(outcome_receipts={"schedule":rs,"players":rp},graded_at=asof.isoformat(),benchmark_sha256=sha(benchmark_path))
    (root/"grade.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("BENCHMARK_GRADE",json.dumps(result,allow_nan=False))


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("mode",choices=["capture","grade"])
    ap.add_argument("--original",type=Path,default=ORIGINAL);ap.add_argument("--benchmark",type=Path)
    ap.add_argument("--output",type=Path,default=Path("fi_benchmark"));a=ap.parse_args()
    if a.mode=="capture":capture(a.original,a.output)
    elif a.benchmark:grade(a.original,a.benchmark,a.output)
    else:ap.error("--benchmark required for grade")
