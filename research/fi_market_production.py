"""FI-MARKET-002: fixed-cohort weekly checkpoints + joint production validation.

Pre-committed before opening Week 15's completed-week checkpoint, no target
player outcomes consulted. The earlier Week 15 interim observation is
descriptive only; primary market labels use the three weekly checkpoints.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import fi_market_followup as track
import fi_participation_audit as pa
import fi_waiver_capture as cap

PROTOCOL="FI-MARKET-002-v1"
SEASON=2026
WEEKS=(15,16,17)
STARTER={"RB":12.,"WR":12.,"TE":10.}
TOLERANCE=.10
THRESHOLD=5.
LABELS=("both","production_only","market_only","neither","unresolved")
PARSER_SHA=track.PARSER_SHA
TRACKER_SHA="84dc878e678861deb9c4ada42ae91d516ee9451a256cf90bb55d85537204b043"
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def utc(value):return cap.utc(value)
def now():return utc(cap.now())

def weeks(schedule):
    result={}
    for w in (*WEEKS,18):
        s=schedule[schedule.season.eq(SEASON)&schedule.game_type.eq("REG")&schedule.week.eq(w)].copy()
        s["kickoff_utc"]=pd.to_datetime(s.gameday.astype(str)+" "+s.gametime.astype(str),format="%Y-%m-%d %H:%M",errors="coerce").dt.tz_localize("America/New_York",ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
        teams=pd.concat([s.home_team,s.away_team])
        if len(s)!=16 or s.game_id.duplicated().any() or s.kickoff_utc.isna().any() or teams.nunique()!=32 or teams.isna().any():raise ValueError(f"Incomplete/ambiguous 16-game schedule {w}")
        result[w]=s
    return result

def window(s,w):
    last=s[w].kickoff_utc.max()
    return last+pd.Timedelta(hours=24),min(last+pd.Timedelta(hours=72),s[w+1].kickoff_utc.min()-pd.Timedelta(minutes=15))

def state(s,w,asof):
    start,end=window(s,w);t=utc(asof)
    final=int(s[w][["home_score","away_score"]].notna().all(axis=1).sum())
    if start>=end:status="NO_VALID_WINDOW"
    elif t>=end:status="WINDOW_CLOSED"
    elif t<start or final!=16:status="NOT_READY"
    else:status="OPEN"
    return dict(week=w,status=status,open_utc=start.isoformat(),close_utc=end.isoformat(),games_final=final,games=16)

def complete(s,w,t):
    start,_=window(s,w)
    return utc(t)>=start and s[w][["home_score","away_score"]].notna().all().all()

def receipt_pair(original,current,baseline,w):
    track.same_request(original,baseline)
    from urllib.parse import urlsplit,parse_qs
    a=urlsplit(original["url"]);b=urlsplit(current["url"])
    q=parse_qs(a.query);r=parse_qs(b.query)
    q["scoringPeriodId"]=[str(w+1)]
    if (a.scheme,a.netloc,a.path)!=(b.scheme,b.netloc,b.path) or q!=r or current["request_filter"]!=original["request_filter"]:raise ValueError("Cross-period request differs beyond week")
    t=utc(original["received_at_utc"]);u=utc(current["received_at_utc"])
    if not t<=utc(current["started_at_utc"])<=u or u-t>pd.Timedelta(minutes=5):raise ValueError("Cross-period captures too far apart")
    return t,u

def crosscheck(original,current):
    out=[]
    if len(original)!=len(current):raise ValueError("Cohort size mismatch")
    for a,b in zip(original,current):
        if a["player_id"]!=b["player_id"] or a["baseline_owned"]!=b["baseline_owned"]:raise ValueError("Cohort misalignment")
        status="matched";hit=None
        if a["status"]!="matched" or b["status"]!="matched":status="unresolved_identity_or_value"
        elif abs(a["current_owned"]-b["current_owned"])>TOLERANCE+1e-8:status="cross_period_disagreement"
        elif (a["delta_pp"]>=THRESHOLD)!=(b["delta_pp"]>=THRESHOLD):status="threshold_disagreement"
        else:hit=a["delta_pp"]>=THRESHOLD
        out.append(dict(player_id=a["player_id"],original=a,current_period=b,status=status,observed_gain_5pp=hit))
    return out

def read_checkpoints(root,baseline,receipt):
    result={}
    for p in sorted((root/"data/fi_market_production").glob("run-*.json")):
        report=json.loads(p.read_text());c=report.get("checkpoint")
        if c is None:continue
        if report["protocol"]!=PROTOCOL or report["baseline_sha256"]!=track.BASE_SHA or report["benchmark_sha256"]!=track.BENCH_SHA or report["script_sha256"]!=sha(Path(__file__)) or report["tracker_sha256"]!=TRACKER_SHA:raise ValueError("Checkpoint protocol mismatch")
        w=c["week"]
        if w not in WEEKS or w in result:raise ValueError("Duplicate primary checkpoint")
        if track.digest(c["rows"])!=c["rows_sha256"]:raise ValueError("Checkpoint row digest mismatch")
        t,u=receipt_pair(c["receipts"]["original"],c["receipts"]["current_period"],receipt,w)
        if not utc(c["window"]["open_utc"])<=t<=u<utc(c["window"]["close_utc"]):raise ValueError("Checkpoint receipt outside registered window")
        a=[r["original"] for r in c["rows"]];b=[r["current_period"] for r in c["rows"]]
        track.verify_rows(a,baseline);track.verify_rows(b,baseline)
        if crosscheck(a,b)!=c["rows"]:raise ValueError("Checkpoint comparison does not replay")
        result[w]=dict(checkpoint=c,path=str(p),sha256=sha(p))
    return result

def market_status(baseline,checkpoints):
    lookup={}
    for w,entry in checkpoints.items():
        c=entry["checkpoint"];t=utc(c["receipts"]["current_period"]["received_at_utc"])
        lookup[w]=({x["player_id"]:x for x in c["rows"]},t)
    out=[]
    for r in baseline:
        if r["market_status"]!="matched" or r["percent_owned"]>30:continue
        observations=[];hits=[]
        for w in WEEKS:
            if w not in lookup:continue
            index,t=lookup[w];item=index[r["player_id"]]
            if item["status"]=="matched":
                observations.append(w)
                if item["observed_gain_5pp"]:hits.append(t)
        status="observed_rise" if hits else "no_sampled_rise" if len(observations)==len(WEEKS) else "unresolved_market"
        out.append(dict(player_id=r["player_id"],name=r["name"],position=r["position"],baseline_owned=r["percent_owned"],
            matched_checkpoint_weeks=observations,market_status=status,first_observed_rise_utc=min(hits).isoformat() if hits else None))
    return out

def score_rows(market,players,s,baseline_receipt):
    p=players[players.season.eq(SEASON)&players.season_type.eq("REG")&players.week.isin(WEEKS)&players.player_id.notna()].copy()
    p=p[p.player_id.isin({r["player_id"] for r in market})]
    if p.duplicated(["player_id","week"]).any():raise ValueError("Ambiguous player outcome rows")
    games={r.game_id:(int(r.week),r.kickoff_utc,{r.home_team,r.away_team}) for w in WEEKS for r in s[w].itertuples()}
    index={}
    for r in p.itertuples():
        game=games.get(r.game_id)
        if game is None or int(r.week)!=game[0] or r.team not in game[2]:raise ValueError("Outcome game/team mismatch")
        if pd.notna(r.fantasy_points_ppr) and np.isfinite(float(r.fantasy_points_ppr)):
            index[(r.player_id,int(r.week))]=(float(r.fantasy_points_ppr),game[1])
    out=[];freeze=utc(baseline_receipt["received_at_utc"])
    for r in market:
        a=[index.get((r["player_id"],w)) for w in WEEKS]
        known=sum(x is not None for x in a);hits=[x[1] for x in a if x is not None and x[0]>=STARTER[r["position"]]]
        production="documented_breakout" if len(hits)>=2 else "unresolved_production" if len(hits)+3-known>=2 else "no_documented_breakout"
        market_hit=r["market_status"]=="observed_rise";prod_hit=production=="documented_breakout"
        if r["market_status"]=="unresolved_market" or production=="unresolved_production":label="unresolved"
        elif market_hit and prod_hit:label="both"
        elif prod_hit:label="production_only"
        elif market_hit:label="market_only"
        else:label="neither"
        first=min(hits) if hits else None; second=sorted(hits)[1] if len(hits)>=2 else None
        mt=utc(r["first_observed_rise_utc"]) if r["first_observed_rise_utc"] else None
        out.append(dict(**r,production_status=production,classification=label,known_weeks=known,starter_weeks=len(hits),
            recorded_points=sum(x[0] for x in a if x is not None),scores={str(w):x[0] if x is not None else None for w,x in zip(WEEKS,a)},
            first_recorded_starter_game_kickoff_utc=first.isoformat() if first is not None else None,
            second_recorded_starter_game_kickoff_utc=second.isoformat() if second is not None else None,
            alert_hours_before_first_recorded_starter_kickoff=float((first-freeze).total_seconds()/3600) if first is not None else None,
            market_observed_before_first_recorded_starter_kickoff=bool(mt<first) if mt is not None and first is not None else None,
            market_observed_before_second_recorded_starter_kickoff=bool(mt<second) if mt is not None and second is not None else None))
    return out

def summaries(rows,picks):
    sets={"all_low_ownership":{r["player_id"] for r in rows},**picks,
          "opportunity_only_vs_both_market_signals":picks["opportunity"]-(picks["percent_owned"]|picks["percent_change"])}
    result={}
    for label,ids in sets.items():
        g=[r for r in rows if r["player_id"] in ids];n=len(g)
        counts=Counter(r["classification"] for r in g)
        prod=Counter(r["production_status"] for r in g);market=Counter(r["market_status"] for r in g)
        k=prod["documented_breakout"];u=prod["unresolved_production"]
        result[label]=dict(n=n,classes={x:counts[x] for x in LABELS},production=dict(prod),market=dict(market),
            documented_breakout_rate_bounds=[k/n,(k+u)/n] if n else None,
            all_three_score_weeks=sum(r["known_weeks"]==3 for r in g),
            market_observed_before_first_recorded_hit=sum(r["market_observed_before_first_recorded_starter_kickoff"] is True for r in g),
            market_observed_before_second_recorded_hit=sum(r["market_observed_before_second_recorded_starter_kickoff"] is True for r in g))
    return result

def run(root,out):
    if out.exists():raise ValueError("Refusing overwrite")
    if sha(root/"research/fi_waiver_capture.py")!=PARSER_SHA or sha(root/"research/fi_market_followup.py")!=TRACKER_SHA:raise ValueError("Locked ownership source changed")
    baseline,receipt,picks=track.cohort(root)
    checkpoints=read_checkpoints(root,baseline,receipt)
    early=track.prior_reports(root,baseline,receipt)
    raw=out.parent/"raw";raw.mkdir(parents=True,exist_ok=True)
    path=raw/"schedule.csv";sr=pa.retrieve_now("schedules/games.csv",path)
    s=weeks(pd.read_csv(path,low_memory=False));t=utc(sr["received_at"])
    windows=[state(s,w,t) for w in WEEKS]
    result=dict(protocol=PROTOCOL,baseline_sha256=track.BASE_SHA,benchmark_sha256=track.BENCH_SHA,script_sha256=sha(Path(__file__)),tracker_sha256=TRACKER_SHA,parser_sha256=PARSER_SHA,
        schedule_receipt=sr,windows=windows,prior_checkpoints=[dict(week=w,path=e["path"],sha256=e["sha256"]) for w,e in checkpoints.items()],
        interim_observation_receipts=[dict(observed_at_utc=x[0].isoformat(),path=x[2],sha256=x[3]) for x in early],
        checkpoint=None,production_status="PENDING_FULL_HORIZON",graded=0,
        limitations=["Primary market rise is >=5 percentage points at one matched weekly checkpoint. No sampled rise requires all three comparable checkpoints, not proof of no intervening rise.",
          "Cross-period agreement within 0.10pp and threshold agreement address consistency, not provider field freshness.",
          "Ownership globally provider-reported; not actual league availability. Missing checkpoints or scores remain unresolved.",
          "Production is two documented starter weeks over Weeks 15–17, not a prediction of actual head-to-head wins.",
          "Kickoffs are event proxies, receipts not update times; lead-time comparisons descriptive, not causation.",
          "Protocol defined after Week 15 kickoff but before any completed-week checkpoint; original selection archive pregame. No reranking."])
    open_weeks=[w for w in WEEKS if state(s,w,t)["status"]=="OPEN" and w not in checkpoints]
    if len(open_weeks)>1:raise ValueError("Overlapping checkpoint windows")
    if open_weeks:
        w=open_weeks[0]
        d1=raw/"original";d2=raw/"current_period";d1.mkdir();d2.mkdir()
        a,ar=cap.get_market(d1,SEASON,15);b,br=cap.get_market(d2,SEASON,w+1)
        t1,t2=receipt_pair(ar,br,receipt,w)
        start,end=window(s,w)
        if not start<=t1<=t2<end:raise ValueError("Checkpoint closed during capture")
        aa,_=track.observation(baseline,a);bb,_=track.observation(baseline,b);track.verify_rows(aa,baseline);track.verify_rows(bb,baseline)
        rows=crosscheck(aa,bb)
        # Refresh schedule; refuse window shift or final-score regression.
        sp=raw/"schedule_final.csv";fr=pa.retrieve_now("schedules/games.csv",sp)
        current=weeks(pd.read_csv(sp,low_memory=False))
        if window(current,w)!=(start,end) or state(current,w,fr["received_at"])["status"]!="OPEN":raise ValueError("Checkpoint window changed")
        c=dict(week=w,window=state(s,w,t),receipts=dict(original=ar,current_period=br,schedule_final=fr),
            rows_sha256=track.digest(rows),rows=rows,match_status=dict(Counter(x["status"] for x in rows)))
        result["checkpoint"]=c;checkpoints[w]=dict(checkpoint=c,path="CURRENT_RUN",sha256=None)
    market=market_status(baseline,checkpoints)
    result["market_status_counts"]=dict(Counter(r["market_status"] for r in market))
    result["tracked_low_ownership"]=len(market)
    result["market_rows"]=market
    done=[w for w in WEEKS if complete(s,w,t)];result["complete_weeks"]=done
    if done==list(WEEKS):
        pp=raw/"player_stats.csv";pr=pa.retrieve_now(f"stats_player/stats_player_week_{SEASON}.csv",pp)
        grades=score_rows(market,pd.read_csv(pp,low_memory=False),s,receipt)
        result.update(production_status="GRADED_RECORDED_OUTCOMES",graded=len(grades),player_receipt=pr,joint_rows=grades,summary=summaries(grades,picks))
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k not in ["checkpoint","market_rows","joint_rows"]},allow_nan=False))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--out",type=Path,required=True);a=p.parse_args();run(a.root,a.out)
