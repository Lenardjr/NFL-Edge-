"""FI-BENCH-003: prospective Week 16 fixed-protocol cohort.

Never issue a premature/incomplete-week forecast. Keep prior model constants,
same forecast formula, same market screen, and the earlier benchmark metrics.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import fi_forward_archive as fi
import fi_benchmark_capture as espn
import fi_waiver_capture as cap
import fi_waiver_breakouts as waiver
import fi_competitive_benchmark as bench
import fi_participation_audit as pa
import fi_pregame_replication as rep

SEASON=2026
WEEK=16
END=18
SEED=Path(bench.FIXED["fi"][0])
SEED_SHA=bench.FIXED["fi"][1]
PROTOCOL="FI-BENCH-003-v1"
LEAD=pd.Timedelta(minutes=15)
SOURCE_LOCK={
    "research/fi_forward_archive.py":"56f78369abb5ab09872329b330a04447417bf8a0d88e6771f93ffe9ba4cd2cf5",
    "research/fi_benchmark_capture.py":"55697421f14c90f00c33a6afc1f4ba9cbfcba8f1feb70c098165f2685c477150",
    "research/fi_waiver_capture.py":"87c194151c6bf391c2ada1afdbc96224785f3a6c563bf159305634c1943d580f",
    "research/fi_waiver_breakouts.py":"f631044aca79efed490aa86bb1a37029203f803abdbcf78cb20edd89bdad78ce",
    "research/fi_competitive_benchmark.py":"ef8d8745458dcc7045bd85adbe368cf3f5f2bd0ec822eb4ee574d946951b1b33",
    "research/fi_participation_audit.py":"012968dd9fb5c2fc263ee53b66950bd6320bb993a1f8d08563156c910de5351c",
    "research/fi_pregame_replication.py":"4540186393ec606cfd7d78b69a196880535317ef00956e27c6d9893a07324885",
    "fantasy_intelligence/pregame_availability_replay.py":"5be09ec64a31757bf2acff307d0cb4f0703ddb9514ba64f66d54d9f0c38d5526",
}


def now():return pd.Timestamp(datetime.now(timezone.utc))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise ValueError("Refusing to overwrite output")
    path.write_text(json.dumps(value,indent=2,allow_nan=False))

def schedule_week(schedule,week):
    s=schedule[schedule.season.eq(SEASON)&schedule.game_type.eq("REG")&schedule.week.eq(week)].copy()
    s["kickoff_utc"]=pd.to_datetime(s.gameday.astype(str)+" "+s.gametime.astype(str),format="%Y-%m-%d %H:%M",errors="coerce").dt.tz_localize("America/New_York",ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
    if s.empty or s.game_id.duplicated().any() or s.kickoff_utc.isna().any():raise ValueError(f"Missing/ambiguous schedule week {week}")
    teams=pd.concat([s.home_team,s.away_team])
    if teams.duplicated().any() or teams.isna().any():raise ValueError("Duplicate or missing scheduled team")
    if week>=15 and (len(s)!=16 or teams.nunique()!=32):raise ValueError(f"Expected 16 games and 32 teams week {week}")
    return s

def gate(schedule,asof):
    asof=bench.utc(asof)
    prior=schedule_week(schedule,WEEK-1);target=schedule_week(schedule,WEEK)
    earliest=target.kickoff_utc.min()-LEAD
    ready=prior.kickoff_utc.max()+pd.Timedelta(hours=24)
    detail=dict(season=SEASON,week=WEEK,end_week=END,asof_utc=asof.isoformat(),
                earliest_capture_utc=ready.isoformat(),cutoff_utc=earliest.isoformat(),
                prior_final_games=int(prior[["home_score","away_score"]].notna().all(axis=1).sum()),
                prior_games=len(prior),target_games=len(target))
    if asof>=earliest or target[["home_score","away_score"]].notna().any().any():
        return dict(status="CLOSED_TARGET_WINDOW",**detail)
    if asof<ready or detail["prior_final_games"]!=len(prior):
        return dict(status="PENDING_PRIOR_WEEK",**detail)
    for w in range(WEEK-4,WEEK):
        s=schedule_week(schedule,w)
        if not s[["home_score","away_score"]].notna().all().all():return dict(status="PENDING_PRIOR_WEEK",**detail)
    for w in range(WEEK,END+1):
        s=schedule_week(schedule,w)
        if s[["home_score","away_score"]].notna().any().any():return dict(status="CLOSED_TARGET_WINDOW",**detail)
    return dict(status="READY",**detail)

def seed_probabilities(root):
    p=root/SEED
    if sha(p)!=SEED_SHA:raise ValueError("Original role calibration archive hash mismatch")
    seed=json.loads(p.read_text());values={}
    for r in seed["candidates"]:
        key=(r["position"],r["rank_group"]);v=r["record_probability"]
        if not 0<=v<=1 or key in values and values[key]!=v:raise ValueError("Inconsistent frozen probabilities")
        values[key]=v
    if set(values)!={(p,r) for p in fi.old.FLOOR for r in ("rank1","rank2plus")}:raise ValueError("Incomplete frozen role strata")
    return values

def prehistory(raw,season_type):
    # Filter BEFORE candidate history validation, identity checks, or features.
    return raw[raw.season.eq(SEASON)&raw[season_type].eq("REG")&raw.week.lt(WEEK)].copy()

def coverage(prior,raw):
    expected={(r.game_id,t) for r in prior.itertuples() for t in (r.home_team,r.away_team)}
    actual=set(zip(raw.game_id,raw.team))
    if not expected.issubset(actual):raise ValueError(f"Incomplete prior-week team/game records: {len(expected-actual)} missing")
    return len(expected)

def target_signature(schedule):
    s=schedule_week(schedule,WEEK)
    return sorted((r.game_id,r.home_team,r.away_team,r.kickoff_utc.isoformat()) for r in s.itertuples())

def make_fi(schedule,depth,players,injuries,freeze,probs):
    s=schedule_week(schedule,WEEK)
    if gate(schedule,freeze)["status"]!="READY":raise ValueError("Forecast outside capture window")
    d,diag=rep.strict_depth(depth)
    if d is None:raise ValueError(f"Depth blocked: {diag}")
    p=prehistory(players,"season_type")
    p=p[p.position.isin(fi.old.FLOOR)&p.player_id.notna()]
    coverage(schedule_week(schedule,WEEK-1),p)
    z,missing,ambiguous=fi.eligible_candidates(d,p,s,injuries,freeze,[],{})
    if z.empty or missing:raise ValueError(f"Empty or incomplete depth coverage: {missing}")
    z["record_probability"]=[probs[(x.position,x.rank_group)] for x in z.itertuples()]
    z["frozen_projection"]=z.component*z.record_probability
    z["decision_projection"]=z.frozen_projection.where(~z.hard_excluded.astype(bool),0.)
    z["model"]=fi.MODEL;z["frozen_at_utc"]=freeze.isoformat()
    rows=json.loads(z.sort_values(["game_id","position","pid"]).to_json(orient="records",double_precision=12))
    if set(r["game_id"] for r in rows)!=set(s.game_id):raise ValueError("Forecast missing target game")
    return rows,dict(missing_depth_teams=missing,ambiguous_candidate_rows=ambiguous,depth_schema=diag)

def market_inputs(p,s,master,payload):
    p=prehistory(p,"season_type");s=prehistory(s,"game_type")
    h=waiver.player_rows(p,SEASON);snaps,diag=waiver.snap_rows(s,master,SEASON)
    f=waiver.features(h,snaps,WEEK)
    if f.empty:raise ValueError("No pregame market features")
    z,market=cap.attach_market(f,master,payload);z["league_status"]="unknown"
    q=z[z.market_status.eq("matched")&z.percent_owned.le(30)].copy()
    if q.empty or not np.isfinite(q[bench.MARKET_MODELS].to_numpy(float)).all():raise ValueError("Common market pool incomplete; no imputation")
    if any(q.groupby("position").size().get(pos,0)<3 for pos in waiver.POSITIONS):raise ValueError("Insufficient market candidates by position")
    shortlist=[]
    for pos,g in q.groupby("position"):
        for method in bench.MARKET_MODELS:
            for rank,r in enumerate(g.sort_values([method,"player_id"],ascending=[False,True]).head(3).to_dict("records"),1):
                shortlist.append(dict(model=method,rank=rank,position=pos,player_id=r["player_id"],name=r["name"],percent_owned=r["percent_owned"],percent_change=r["percent_change"]))
    return cap.clean(z.to_dict("records")),cap.clean(shortlist),dict(candidates=len(z),matched=int(z.market_status.eq("matched").sum()),matched_low_ownership=len(q),market=market,snap_diag=diag)

def verify(bundle):
    m=bundle["manifest"]
    if m["protocol"]!=PROTOCOL or m.get("season")!=SEASON or m.get("week")!=WEEK or m.get("end_week")!=END or m["seed_sha256"]!=SEED_SHA:raise ValueError("Protocol identity mismatch")
    for k in ["fi_candidates","espn_pairs","market_candidates","market_shortlist"]:
        if digest(bundle[k])!=m["section_hashes"][k]:raise ValueError(f"Section digest mismatch {k}")
    start=bench.utc(m["fi_frozen_at"]);end=bench.utc(m["final_frozen_at"]);cutoff=bench.utc(m["cutoff_utc"])
    if not bench.utc(m["earliest_capture_utc"])<=start<=end<cutoff or end-start>pd.Timedelta(minutes=60):raise ValueError("Bundle not frozen pregame or capture timing exceeded")
    if any(bench.utc(r["received_at"])>end for r in m["receipts"].values()):raise ValueError("Post-freeze source receipt")
    original=pd.DataFrame(bundle["fi_candidates"]);paired=pd.DataFrame(bundle["espn_pairs"])
    keys=["season","week","game_id","pid","team","position","kickoff_utc"]
    v=paired.merge(original,on=keys,how="outer",validate="one_to_one",suffixes=("","_fi"),indicator=True)
    if not v._merge.eq("both").all() or set(v.week)!={WEEK} or set(v.season)!={SEASON}:raise ValueError("Match identity mismatch")
    for field in ["baseline","component","decision_projection","frozen_projection"]:
        if not v[field].eq(v[field+"_fi"]).all():raise ValueError("FI projection altered")
    if not v.kickoff_utc.map(lambda x:bench.utc(x)>=cutoff+LEAD).all():raise ValueError("Kickoff/cutoff mismatch")
    q=paired[paired.status.eq("matched")].copy()
    if q.empty or not np.isfinite(q[bench.MODELS].to_numpy(float)).all():raise ValueError("No matched projections")
    for r in q.to_dict("records"):
        if bench.utc(r["fi_frozen_at"])!=start or bench.utc(r["espn_received_at"])!=bench.utc(m["receipts"]["espn"]["received_at"]) or not start<=bench.utc(r["espn_received_at"])<=end:raise ValueError("Unmatched source timing")
    market=pd.DataFrame(bundle["market_candidates"])
    if market.player_id.duplicated().any():raise ValueError("Duplicate market candidate")
    market=market[market.market_status.eq("matched")&market.percent_owned.le(30)]
    if not np.isfinite(market[bench.MARKET_MODELS].to_numpy(float)).all():raise ValueError("Incomplete market fields")
    short=pd.DataFrame(bundle["market_shortlist"])
    for pos,g in market.groupby("position"):
        for method in bench.MARKET_MODELS:
            selected=g.sort_values([method,"player_id"],ascending=[False,True]).head(3).player_id.tolist()
            expected=short[short.position.eq(pos)&short.model.eq(method)].sort_values("rank").player_id.tolist()
            if selected!=expected or len(selected)!=3:raise ValueError("Shortlist altered")
    if len(short)!=36:raise ValueError("Incomplete comparison shortlist")
    return q,market,short

def check_sources(root):
    for p,expected in SOURCE_LOCK.items():
        if sha(root/p)!=expected:raise ValueError("Locked source changed: "+p)
    return {**SOURCE_LOCK,"protocol_script":sha(Path(__file__))}

def capture(root,out):
    source_hashes=check_sources(root)
    probs=seed_probabilities(root)
    prior_frozen=[]
    for p in sorted((root/"data/fi_week16_protocol").glob("capture-*.json")):
        if json.loads(p.read_text()).get("status")=="FROZEN_PRE_GAME":prior_frozen.append(str(p))
    if prior_frozen:
        if len(prior_frozen)!=1:raise ValueError("Multiple primary archives; resolve before continuing")
        write(out,dict(protocol=PROTOCOL,status="ALREADY_FROZEN",primary_archive=prior_frozen[0],predictions_frozen=0))
        return
    raw=out.parent/"raw";raw.mkdir(parents=True,exist_ok=True)
    sp=raw/"schedule.csv";receipt=pa.retrieve_now("schedules/games.csv",sp)
    schedule=pd.read_csv(sp,low_memory=False);status=gate(schedule,receipt["received_at"])
    result={"protocol":PROTOCOL,**status,"schedule_receipt":receipt,"source_hashes":source_hashes,"predictions_frozen":0,"outcomes_graded":0}
    if status["status"]!="READY":
        write(out,result);print(json.dumps(result));return
    # Only acquire feature and market sources after completion/readiness gate.
    receipts={"schedule_initial":receipt};data={}
    for name,rel in [("players",f"stats_player/stats_player_week_{SEASON}.csv"),("depth",f"depth_charts/depth_charts_{SEASON}.csv"),("injuries",f"injuries/injuries_{SEASON}.csv"),("master","players/players.csv"),("snaps",f"snap_counts/snap_counts_{SEASON}.csv")]:
        p=raw/(name+".csv");receipts[name]=pa.retrieve_now(rel,p);data[name]=pd.read_csv(p,low_memory=False)
    coverage(schedule_week(schedule,WEEK-1),prehistory(data["snaps"],"game_type"))
    freeze=now()
    candidates,diag=make_fi(schedule,data["depth"],data["players"],data["injuries"],freeze,probs)
    payload,receipts["espn"]=espn.fetch_espn(SEASON,WEEK,raw/"espn_projection.json")
    pairs,pdiag=espn.match(dict(manifest=dict(frozen_at_utc=freeze.isoformat()),candidates=candidates),data["master"],payload,receipts["espn"])
    market_payload,mreceipt=cap.get_market(raw,SEASON,WEEK)
    receipts["market"]={**mreceipt,"received_at":mreceipt["received_at_utc"]}
    mc,short,mdiag=market_inputs(data["players"],data["snaps"],data["master"],market_payload)
    final=raw/"schedule_final.csv";receipts["schedule_final"]=pa.retrieve_now("schedules/games.csv",final)
    latest=pd.read_csv(final,low_memory=False);finished=now()
    s2=gate(latest,finished)
    if s2["status"]!="READY" or target_signature(latest)!=target_signature(schedule):raise ValueError("Target schedule changed or cutoff passed")
    bundle=dict(manifest=dict(protocol=PROTOCOL,season=SEASON,week=WEEK,end_week=END,seed_sha256=SEED_SHA,
        source_hashes=source_hashes,role_probabilities={f"{p}/{r}":v for (p,r),v in probs.items()},fi_frozen_at=freeze.isoformat(),final_frozen_at=finished.isoformat(),
        cutoff_utc=s2["cutoff_utc"],earliest_capture_utc=s2["earliest_capture_utc"],receipts=receipts,projection_diagnostics=diag,espn_diagnostics=pdiag,market_diagnostics=mdiag,
        official_inactive_events=0,limitations=["Week 18 included only to preserve the fixed 3-week research horizon; teams may rest players.", "ESPN weekly projection stat rescore and global ownership are not verified display or league data.", "No official inactive events and no health inferred from missing report.", "Missing point outcomes unresolved; correlated pairs; no claim of advantage."]),
        fi_candidates=candidates,espn_pairs=pairs,market_candidates=mc,market_shortlist=short)
    bundle["manifest"]["section_hashes"]={k:digest(bundle[k]) for k in ["fi_candidates","espn_pairs","market_candidates","market_shortlist"]}
    z,q,short=verify(bundle)
    result=dict(protocol=PROTOCOL,status="FROZEN_PRE_GAME",predictions_frozen=len(candidates),espn_matched=len(z),market_candidates=len(q),audit=bench.audit(z,q,short),bundle=bundle)
    write(out,result);print(json.dumps({k:v for k,v in result.items() if k not in ["bundle","audit"]}))

def grade(archive,out,root):
    sources=check_sources(root)
    frozen=json.loads(archive.read_text())
    if frozen["status"]!="FROZEN_PRE_GAME":raise ValueError("Not an actual pregame archive")
    if frozen["bundle"]["manifest"]["source_hashes"]!=sources:raise ValueError("Grader source version differs from freeze")
    z,q,short=verify(frozen["bundle"])
    raw=out.parent/"raw";raw.mkdir(parents=True,exist_ok=True)
    s=raw/"schedule.csv";sr=pa.retrieve_now("schedules/games.csv",s);schedule=pd.read_csv(s,low_memory=False);asof=bench.utc(sr["received_at"])
    p=pd.DataFrame();pr=None
    if bench.complete(schedule,SEASON,WEEK,asof,24):
        fp=raw/"players.csv";pr=pa.retrieve_now(f"stats_player/stats_player_week_{SEASON}.csv",fp);p=pd.read_csv(fp,low_memory=False)
        p=p[p.season.eq(SEASON)&p.season_type.eq("REG")].copy()
    result=dict(protocol=PROTOCOL,archive_sha256=sha(archive),status="EVALUATED_GATES",
        projection=bench.grade_projection(z,schedule,p,asof),market=bench.grade_market(short,{"season":SEASON,"week":WEEK,"end_week":END},schedule,p,asof),
        receipts=dict(schedule=sr,players=pr))
    write(out,result);print(json.dumps({k:v for k,v in result.items() if k not in ["projection","market"]}))

def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["capture","grade"]);p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--out",type=Path,required=True);p.add_argument("--archive",type=Path);args=p.parse_args()
    if args.mode=="capture":capture(args.root,args.out)
    elif args.archive:grade(args.archive,args.out,args.root)
    else:p.error("--archive required")
if __name__=="__main__":main()
