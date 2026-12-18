"""FI-MARKET-001: longitudinal, fixed-cohort observations of provider ownership.

No reranking, actual fantasy scores, league transactions, or new candidate
screen. Same original request as FI-WAIVER-003. The provider does not supply
field publication times; receipt time is not the true crossing time.
"""
import argparse
from pathlib import Path
import hashlib
import json
import math
from collections import Counter
from statistics import mean,median
import fi_waiver_capture as cap

BASE=Path("data/fi_waiver_forward/run-49905684999-1.json")
BASE_SHA="528e1e737a17a4733b9c8655bcbed5a4d0984199daa12599b237cfa7f9a6ad63"
BENCH=Path("data/fi_competitive_benchmark/run-50306764486-1.json")
BENCH_SHA="694c98faac9020a654395701c821e4c57363011e434cb6eedec71b8c07bbe383"
MODELS=("opportunity","recent_points","percent_owned","percent_change")
PROTOCOL="FI-MARKET-001-v1"
PARSER_SHA="87c194151c6bf391c2ada1afdbc96224785f3a6c563bf159305634c1943d580f"
THRESHOLDS=("gain_5pp","cross_30","cross_50")

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def checked(path,expected):
    if sha(path)!=expected:raise ValueError("Frozen input hash mismatch: "+str(path))
    return json.loads(path.read_text())
def band(x):
    return "0-1" if x<=1 else "1-5" if x<=5 else "5-15" if x<=15 else "15-30"

def cohort(root):
    w=checked(root/BASE,BASE_SHA);b=checked(root/BENCH,BENCH_SHA)
    m=w["manifest"];receipt=m["source_receipts"]["espn_market_raw.json"]
    if m["season"]!=2026 or m["week"]!=15 or cap.utc(receipt["received_at_utc"])>cap.utc(m["frozen_at_utc"]) or cap.utc(m["frozen_at_utc"])>=cap.utc(m["pre_first_game_cutoff_utc"]):raise ValueError("Invalid baseline timing")
    rows=w["candidates"]
    ids=[r["player_id"] for r in rows];espn=[r["espn_id"] for r in rows if r["espn_id"] is not None]
    if len(rows)!=238 or len(set(ids))!=len(ids) or len(set(espn))!=len(espn):raise ValueError("Ambiguous baseline identity")
    matched=[r for r in rows if r["market_status"]=="matched" and cap.real_number(r["percent_owned"],0,100) is not None]
    low=[r for r in matched if r["percent_owned"]<=30]
    if len(matched)!=237 or len(low)!=194:raise ValueError("Baseline coverage mismatch")
    # Reconstruct exact original common-market comparator lists and verify
    # previously committed benchmark report, not a new ranking.
    picks={}
    for model in MODELS:
        p=[]
        for pos in ("RB","TE","WR"):
            g=[r for r in low if r["position"]==pos]
            if any(cap.real_number(r[model],-100000,100000) is None for r in g):raise ValueError("Incomplete original ranking input")
            p.extend(r["player_id"] for r in sorted(g,key=lambda r:(-r[model],r["player_id"]))[:3])
        archived=[r["player_id"] for r in b["audit"]["shortlist"] if r["model"]==model]
        if p!=archived or len(set(p))!=9:raise ValueError("Original benchmark shortlist mismatch")
        picks[model]=set(p)
        if model in ("opportunity","recent_points"):
            orig=[r["player_id"] for r in w["rankings"] if r["pool"]=="market_low_ownership" and r["model"]==model]
            if p!=orig:raise ValueError("Original waiver shortlist mismatch")
    return rows,receipt,picks

def same_request(receipt,baseline):
    if receipt.get("url")!=baseline["url"] or receipt.get("request_filter")!=baseline["request_filter"]:raise ValueError("Provider request changed")
    if cap.utc(receipt["started_at_utc"])>cap.utc(receipt["received_at_utc"]) or cap.utc(receipt["received_at_utc"])<=cap.utc(baseline["received_at_utc"]):raise ValueError("Invalid observation receipt time")

def observation(rows,payload):
    parsed,diag=cap.parse_market(payload);out=[]
    for r in rows:
        before=r["percent_owned"] if r["market_status"]=="matched" else None
        p=parsed.get(r["espn_id"])
        status="matched";after=None
        if before is None:status="unresolved_baseline"
        elif p is None:status="missing_or_duplicate_provider_id"
        elif p["market_position"]!=r["position"]:status="position_mismatch"
        elif p["market_team"]!=cap.ALIASES.get(r["team"],r["team"]):status="team_mismatch"
        elif p["percent_owned"] is None:status="missing_or_invalid_ownership"
        else:after=p["percent_owned"]
        delta=round(after-before,8) if after is not None else None
        out.append(dict(player_id=r["player_id"],espn_id=r["espn_id"],name=r["name"],position=r["position"],baseline_team=r["team"],
           baseline_owned=before,baseline_low=before is not None and before<=30,current_team=p["market_team"] if p else None,
           current_position=p["market_position"] if p else None,current_owned=after,status=status,delta_pp=delta,
           current_started=p["percent_started"] if status=="matched" else None,
           provider_reported_change=p["percent_change"] if status=="matched" else None))
    return out,diag

def threshold(r,key):
    if r["status"]!="matched":return None
    if key=="gain_5pp":return r["delta_pp"]>=5
    if key=="cross_30":return r["baseline_owned"]<=30 and r["current_owned"]>30
    if key=="cross_50":return r["baseline_owned"]<50 and r["current_owned"]>=50
    raise ValueError(key)

def verify_rows(observed,baseline):
    if len(observed)!=len(baseline):raise ValueError("Fixed cohort count changed")
    for r,b in zip(observed,baseline):
        before=b["percent_owned"] if b["market_status"]=="matched" else None
        if (r["player_id"],r["espn_id"],r["position"],r["baseline_team"],r["baseline_owned"])!=(b["player_id"],b["espn_id"],b["position"],b["team"],before):raise ValueError("Baseline identity/value changed")
        if r["baseline_low"]!=(before is not None and before<=30):raise ValueError("Baseline pool changed")
        if r["status"]=="matched":
            if before is None or cap.real_number(r["current_owned"],0,100) is None or r["current_position"]!=b["position"] or r["current_team"]!=cap.ALIASES.get(b["team"],b["team"]) or r["delta_pp"]!=round(r["current_owned"]-before,8):raise ValueError("Invalid comparable ownership value")
        elif r["current_owned"] is not None or r["delta_pp"] is not None:raise ValueError("Unresolved row imputed")

def prior_reports(root,baseline,receipt):
    results=[]
    for p in sorted((root/"data/fi_market_followup").glob("observe-*.json")):
        x=json.loads(p.read_text())
        if x["protocol"]!=PROTOCOL or x["baseline_sha256"]!=BASE_SHA or x["benchmark_sha256"]!=BENCH_SHA:raise ValueError("Prior observation source/version mismatch")
        if digest(x["rows"])!=x["rows_sha256"]:raise ValueError("Prior observation row digest mismatch")
        same_request(x["receipt"],receipt);verify_rows(x["rows"],baseline)
        results.append((cap.utc(x["receipt"]["received_at_utc"]),x["rows"],str(p),sha(p)))
    results.sort(key=lambda x:x[0])
    if len(set(x[0] for x in results))!=len(results):raise ValueError("Duplicate receipt timestamps")
    return results

def summarize(observed,picks):
    low=[r for r in observed if r["baseline_low"]]
    groups={"all_low_ownership":set(r["player_id"] for r in low),**picks,
       "opportunity_only_vs_both_market_signals":picks["opportunity"]-(picks["percent_owned"]|picks["percent_change"])}
    peers={}
    for r in low:
        if r["status"]=="matched":peers.setdefault((r["position"],band(r["baseline_owned"])),[]).append(r)
    res={}
    for label,ids in groups.items():
        g=[r for r in low if r["player_id"] in ids];known=[r for r in g if r["status"]=="matched"]
        a=[r["delta_pp"] for r in known];relative=[]
        for r in known:
            others=[x["delta_pp"] for x in peers[(r["position"],band(r["baseline_owned"]))] if x["player_id"]!=r["player_id"]]
            if others:relative.append(r["delta_pp"]-median(others))
        n=len(g);missing=n-len(a)
        thresholds={}
        for t in THRESHOLDS:
            hits=sum(threshold(r,t) is True for r in g)
            thresholds[t]=dict(observed_hits=hits,unresolved=missing,min_fraction=hits/n if n else None,max_fraction=(hits+missing)/n if n else None)
        res[label]=dict(n=n,matched=len(a),unresolved=missing,mean_delta_pp=mean(a) if a else None,median_delta_pp=median(a) if a else None,
                        mean_delta_vs_same_position_band_peer_median_pp=mean(relative) if relative else None,peer_matched=len(relative),
                        increased=sum(x>0 for x in a),decreased=sum(x<0 for x in a),unchanged=sum(x==0 for x in a),thresholds=thresholds)
    return res

def timeline(rows,history,current_time,baseline_receipt):
    times=[x[0] for x in history]+[current_time]
    if times!=sorted(times) or len(set(times))!=len(times):raise ValueError("Nonmonotonic observation times")
    prev=[x[1] for x in history]+[rows]
    start=cap.utc(baseline_receipt["received_at_utc"]);out=[]
    for i,r in enumerate(rows):
        if not r["baseline_low"]:continue
        first={}
        for key in THRESHOLDS:
            hits=[t for t,rs in zip(times,prev) if threshold(rs[i],key) is True]
            first[key]={"observed_at_utc":hits[0].isoformat(),"hours_since_baseline_receipt":float((hits[0]-start).total_seconds()/3600)} if hits else None
        out.append(dict(player_id=r["player_id"],matched_observations=sum(rs[i]["status"]=="matched" for rs in prev),first_observed=first))
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    if args.out.exists():raise ValueError("Refusing to overwrite observation")
    if sha(args.root/"research/fi_waiver_capture.py")!=PARSER_SHA:raise ValueError("Frozen parser source changed")
    baseline,receipt,picks=cohort(args.root)
    history=prior_reports(args.root,baseline,receipt)
    raw=args.out.parent/"raw";raw.mkdir(parents=True,exist_ok=True)
    # Exact Week 15 request retained even if the study continues into later weeks.
    # Later-period freshness/cross-period comparability is NOT independently verified.
    payload,observation_receipt=cap.get_market(raw,2026,15)
    same_request(observation_receipt,receipt)
    observed,diag=observation(baseline,payload);verify_rows(observed,baseline)
    now=cap.utc(observation_receipt["received_at_utc"])
    stats=summarize(observed,picks)
    result=dict(protocol=PROTOCOL,baseline_sha256=BASE_SHA,benchmark_sha256=BENCH_SHA,parser_sha256=PARSER_SHA,protocol_script_sha256=sha(Path(__file__)),
       baseline_receipt=receipt,receipt=observation_receipt,elapsed_hours=float((now-cap.utc(receipt["received_at_utc"])).total_seconds()/3600),
       raw_payload_identical_to_baseline=observation_receipt["sha256"]==receipt["sha256"],prior_observations=[dict(path=x[2],sha256=x[3],observed_at_utc=x[0].isoformat()) for x in history],
       status_counts=dict(Counter(r["status"] for r in observed)),provider_diagnostics=diag,summary=stats,
       rows_sha256=digest(observed),rows=observed,timeline=timeline(observed,history,now,receipt),
       production_status="NOT_GRADED_BY_THIS_MARKET_OBSERVER",
       limitations=["Receipt is observation time, not provider publication or first actual crossing time; intermittent snapshots can miss movement.",
                    "Same anonymous Week 15 query, global percentOwned; provider caching/freshness and later-period comparability not independently verified.",
                    "Original cohort retained even after a player leaves low-ownership range or candidate screen. Unresolved never treated as zero.",
                    "5pp, >30 and >=50 thresholds descriptive; overlap and baseline-dependent ceilings; peer medians descriptive, not causal.",
                    "The extra market-followup methodology was defined after Week 15 began, before consulting followup values. No production or league-specific availability inferred."])
    if stats["all_low_ownership"]["matched"]==0:raise ValueError("No matched original low-ownership observations")
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k not in ["rows","timeline"]},allow_nan=False))
if __name__=="__main__":main()
