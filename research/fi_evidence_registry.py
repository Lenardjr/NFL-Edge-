"""FI-REGISTRY-001: auditable research evidence, no production promotion.

Archive paths and SHA-256s are pinned for this edition. Later artifacts are
reported as unreviewed, not silently used to upgrade a module's status.
Historical samples overlap: no pooled win rate or global confidence score.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

VERSION="FI-REGISTRY-001-v1"
SOURCES={
 "draft_value":("data/fi_draft_research/expanded-run-49856068945-2.json","db431d5179c5cb198cd4d95f1f5ddcb7e2f25649aa4667e3f9e525da53d7f78e"),
 "draft_room":("data/fi_draft_research/adaptive-run-49862790727-1.json","dcd28417c41fe02e8dc06787ae7005cfadb43c08760086434578f3475f4faa4a"),
 "waiver":("data/fi_waiver_research/breakouts-run-49864045490-1.json","6cc9417c3f158d4e70765bcb7c86fdf9db2359cd94e16725718af13ea1c8cdf0"),
 "waiver_alert":("data/fi_waiver_research/alerts-run-49871121618-1.json","e07b6023a39940fddbb674fdbda13e58d08597e09b0db793a6fc390634d7166e"),
 "acquisition":("data/fi_acquisition_research/run-49917514906-1.json","c3f7a1d780d35049d5a4fc33b141d6a178c495de6b47160d786373284dbf61ab"),
 "trade":("data/fi_trade_research/run-49919125708-1.json","1af27a87429a1c3b2a6cb335c8c27ec5d3c1656d772e48216ef9420f6a829265"),
 "benchmark":("data/fi_competitive_benchmark/run-50306764486-1.json","694c98faac9020a654395701c821e4c57363011e434cb6eedec71b8c07bbe383"),
 "week16":("data/fi_week16_protocol/capture-50307892248-1.json","9ccc7145b4b037556b5bd890b076be2138a2cee902eade50faed57f865a27806"),
 "market":("data/fi_market_followup/observe-50322341261-1.json","9ee5b92e299eab7f5e13188d4ea760bff7f91a4cb5bd0fbba148aa7596d0b5ba"),
 "joint":("data/fi_market_production/run-50323421629-1.json","0d8a6f182e8aff732e0b60b83c78e830509a65b62a1b79906ec9176688907f21"),
 "intake":("data/fi_acquisition_research/readiness-49905684999-1.json","fd00f163284b85105b1c1165112534fd4494fa551c93f86f927937a0f2e0ff3f"),
 "forecast_doc":("docs/fi-pregame-002.md","c0a4da0b7455d38fad7a2e48632dc186e5ec2d81e8a512841b97c66eceaecee3"),
 "lineup_doc":("docs/fi-lineup-002.md","f248b2a74bae9da67f88ef9857c00605a99e2876a8162d9ed3f3c4b0407c292c"),
 "availability_doc":("docs/fi-avail-003.md","73a3de058b7b446f20438dd898ec330ccd96580da0bfafd8e4a1d32eb892fba1"),
 "draft_room_doc":("docs/fi-draft-006.md","8ae891abc0ab7f07c5f524311ea5dc629162fa4eabc4d86c64a269e9898e9ced"),
 "waiver_alert_doc":("docs/fi-waiver-002.md","c7e3407f6ea741f2a9350959354f011a07b686d88166702596351de534100551"),
 "acquisition_doc":("docs/fi-acquisition-001.md","620f5e9dde6018e5fb950faed24ed5e0d906a464926db3ebf5af951c830fff8a"),
 "trade_doc":("docs/fi-trade-001.md","14eed4aa08545ae5e13bedbb801b03b41d151cdfe4737e7a77affb77952a1f99"),
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(root):
    result={}
    for name,(rel,expected) in SOURCES.items():
        p=root/rel
        if sha(p)!=expected:raise ValueError("Evidence digest changed: "+rel)
        result[name]=json.loads(p.read_text()) if p.suffix==".json" else p.read_text()
    return result

def one(rows,**k):
    found=[r for r in rows if all(r.get(a)==b for a,b in k.items())]
    if len(found)!=1:raise ValueError(f"Expected exactly one comparable metric {k}, got {len(found)}")
    return found[0]

def table(doc,label):
    found=[x.strip().strip("|").split("|") for x in doc.splitlines() if x.startswith("| "+label+" |")]
    if len(found)!=1:raise ValueError("Missing or ambiguous documented metric: "+label)
    return [x.strip() for x in found[0]]

def entry(name,kind,status,sources,metric,retain,limit,missing):
    # A positive backtest never by itself authorizes an actual recommendation.
    if not missing:raise ValueError("Research entry must record open release criteria")
    return dict(name=name,evidence_kind=kind,status=status,source_ids=sources,metrics=metric,research_decision=retain,
        limitations=limit,unmet_release_criteria=missing,production_eligible=False)

def build(d):
    entries={}
    a=d["draft_value"]
    rows=a["expanded_training_recent"]
    v=[one(rows,season="ALL",position="ALL",cohort="recorded",model=m) for m in ("market","blend","ridge_history","ridge_all")]
    if len({x["n"] for x in v})!=1:raise ValueError("Unmatched point prediction cohort")
    entries["draft_value"]=entry("Preseason player valuation","retrospective_walk_forward","MIXED",["draft_value"],
        dict(test_seasons="2023–25",n=v[0]["n"],mae={x["model"]:x["mae"] for x in v},unit="17-game-equivalent season PPR absolute error",
             adp_mock_drafts=sum(x["total_drafts"] for x in a["coverage"]),mock_adp_seasons=len(a["coverage"])),
        "Retain simple blend and history ridge as research comparators; generic all-feature model did not beat market MAE.",
        ["Reused historical seasons, revised statistics, mock 12-team ADP not actual user price; point error not pick value."],
        ["Independent timestamped preseason forecast season","Verified league-specific ADP/scoring and actual decisions"])
    a=d["draft_room"];rows=a["comparisons"]
    metrics={}
    for f in ("8_combined","12_standard"):
        v=[one(rows,panel="all",format=f,sample="common",reference="adp",strategy=m) for m in ("market_value","early_scarcity","format_hybrid","starter_scarcity")]
        if len({x["n"] for x in v})!=1:raise ValueError("Unmatched draft rooms")
        metrics[f]=dict(resolved=v[0]["n"],mean_season_points_vs_adp={x["strategy"]:x["mean_edge"] for x in v},
            positive_years={x["strategy"]:x["positive_years"] for x in v})
    entries["draft_construction"]=entry("Draft roster construction","synthetic_roster_simulation","FORMAT_DEPENDENT",["draft_room","draft_room_doc"],
        dict(attempts=a["scenarios"],resolved=sum(x["resolved"] for x in metrics.values()),formats=metrics),
        "8 combined: market positional scarcity. 12 standard: starter-adaptive scarcity as a candidate, compare with market.",
        ["Static preseason lineup totals; incomplete common cases; same seasons; repeated noise seeds; 12-team adaptive advantage sensitive to 2019."],
        ["Independent draft-room and season validation","Full league slots, actual draft prices and weekly roster management"])
    f=table(d["forecast_doc"],"baseline");r=table(d["forecast_doc"],"qb_role_adjusted")
    entries["weekly_forecast"]=entry("Weekly player forecasting","documented_retrospective_replay","RESEARCH_CANDIDATE",["forecast_doc","benchmark"],
        dict(candidate_player_weeks=2407,baseline_mae_all=float(f[1]),role_adjusted_mae_all=float(r[1]),
             baseline_mae_recorded=float(f[2]),role_adjusted_mae_recorded=float(r[2]),source_note="Historical documentation; no per-row durable archive reviewed here."),
        "Retain locked position/rank role forecast alongside simple baseline.",
        ["2025–26 only; earlier depth source schema blocked; 2026 informed model; all-candidate metric uses missing record as zero proxy, unlike recorded-only MAE."],
        ["Prospective matched actual scores vs external comparator","Independent verification of point-in-time depth and missing participation"])
    b=table(d["lineup_doc"],"baseline_mean");c=table(d["lineup_doc"],"component_mean")
    entries["lineup"]=entry("Start/sit lineup decisions","documented_synthetic_replay","MIXED",["lineup_doc"],
        dict(synthetic_matchups=2981,baseline_win_equivalents=int(b[1]),component_mean_win_equivalents=int(c[1]),component_net=int(c[3])),
        "Keep component mean as comparison, not a proven better lineup decision; reject complexity for now.",
        ["Overlapping synthetic rosters with observed participation; descriptive interval includes zero; not real win rates."],
        ["Pregame verified participation","Independent real lineup decisions and actual league score comparisons"])
    if "409 lacked a scoring row" not in d["availability_doc"] or "32 had positive offensive snaps" not in d["availability_doc"]:raise ValueError("Availability source statement changed")
    entries["availability"]=entry("Availability and injury risk","documented_source_audit","SOURCE_BLOCKED",["availability_doc"],
        dict(eligible_player_weeks=2407,missing_scoring_rows=409,missing_score_with_offensive_snaps=32,official_inactive_validation=False),
        "No inactive inference from absent scoring rows; require independently timestamped official inactive evidence.",
        ["Historical injury reports lack timestamps; no validated official inactive extractor."],
        ["Validated live inactive source","Point-in-time injury report and game/player identity checks"])
    a=d["waiver"];b=d["waiver_alert"]
    summaries={}
    for m in ("opportunity","recent_points"):
        v=[one(a["comparisons"],pool="all",position=p,model=m,span="all") for p in ("RB","WR","TE")]
        n=sum(x["n"] for x in v);hits=sum(x["hits"] for x in v);unknown=sum(x["possible_unresolved"] for x in v)
        cool=one(b["summaries"],mode="cooldown",model=m,position="ALL",span="all")
        late=one(b["summaries"],mode="late_cooldown",model=m,position="ALL",span="all")
        summaries[m]=dict(original_n=n,original_hits=hits,original_rate=hits/n,original_possible_unresolved=unknown,
             cooldown_n=cool["n"],cooldown_hits=cool["hits"],cooldown_rate=cool["hit_rate"],
             late_known_n=late["n"],late_known_hits=late["hits"],late_known_rate=late["hit_rate"])
    entries["waiver"]=entry("Breakout and waiver identification","retrospective_proxy","PROMISING_BUT_ATTENUATED",["waiver","waiver_alert","waiver_alert_doc"],
        dict(candidate_rows=a["candidate_rows"],strategies=summaries,original_advantage_pp=100*(summaries["opportunity"]["original_rate"]-summaries["recent_points"]["original_rate"]),
             cooldown_advantage_pp=100*(summaries["opportunity"]["cooldown_rate"]-summaries["recent_points"]["cooldown_rate"])),
        "Opportunity signal retained, particularly TE; keep recent points comparator. No universal lead-time advantage.",
        ["Low recent rank and known-late mock ADP are availability proxies; repeated alerts inflate unfiltered gap; missing bounds overlap."],
        ["Prospective fixed selections and documented production","Verified league acquisition availability/costs"])
    for key,label in (("acquisition","Roster-aware acquisition"),("trade","Trade valuation and retention")):
        a=d[key];metrics={}
        for f in ("8_combined","12_standard"):
            vs=[one(a["metrics"],format=f,strategy=m,contrast="normal_vs_hold",sample="common",span="all") for m in a["methods"]]
            if len({v["resolved"] for v in vs})!=1:raise ValueError("Unmatched roster decision samples")
            attempts=one(a["usage"],format=f,strategy="hold")["scenarios"]
            if vs[0]["resolved"]>attempts:raise ValueError("Resolved count exceeds attempted scenarios")
            metrics[f]=dict(resolved=vs[0]["resolved"],attempts=attempts,mean_three_week_lineup_points_vs_hold={v["strategy"]:v["mean_edge"] for v in vs})
        detail=dict(attempts=a["scenarios"],resolved=sum(x["resolved"] for x in metrics.values()),formats=metrics)
        if key=="trade":
            ra=[x for x in a["retention_audit"] if x["contrast"]=="normal_vs_hold"]
            detail["retention_harmful_avoided"]=sum(x["harmful_avoided"] for x in ra);detail["retention_profitable_forgone"]=sum(x["profitable_forgone"] for x in ra)
            retain="Roster-value candidate, retention sensitivity warning rather than automatic veto. Check counterparty gain."
            limits=["Simulated room and one counterparty, no actual trade acceptance/prices; missing compared scores unresolved; not independent."]
            missing=["Actual league rosters, settings, legal offer and counterpart willingness","Prospective accepted-trade evaluation"]
            refs=["trade","trade_doc"]
        else:
            detail["verified_provider_ids_for_intake"]=d["intake"]["source"]["verified_provider_ids"]
            retain="8 combined: roster-value candidate; 12 standard normal: opportunity candidate, retain roster-value as depth-stress comparator."
            limits=["Synthetic fresh rooms, protected projected starters, fixed three-week lineup; absence stress not calibrated injury probability; only common resolved cases."]
            missing=["Actual league availability, complete roster and transaction costs","Prospective roster-aware acquisition evaluation"]
            refs=["acquisition","acquisition_doc","intake"]
        entries[key]=entry(label,"synthetic_roster_simulation","FORMAT_DEPENDENT" if key=="acquisition" else "RESEARCH_CANDIDATE",refs,detail,retain,limits,missing)
    a=d["market"];q=d["joint"]
    entries["market"]=entry("Market anticipation","prospective_input_observation","INTERIM_NO_PRODUCTION_GRADE",["market","joint"],
        dict(hours=a["elapsed_hours"],fixed_low_ownership=a["summary"]["all_low_ownership"]["n"],
             matched=a["summary"]["all_low_ownership"]["matched"],mean_ownership_change_pp={m:a["summary"][m]["mean_delta_pp"] for m in ("opportunity","recent_points","percent_owned","percent_change")},
             gain_5pp_hits=a["summary"]["all_low_ownership"]["thresholds"]["gain_5pp"]["observed_hits"],joint_graded=q["graded"],
             primary_market_unresolved=q["market_status_counts"]["unresolved_market"]),
        "Continue fixed cohort tracking; market momentum led interim ownership growth; ownership alone is not production.",
        ["Only one interim follow-up, global provider ownership, no calibrated lead time or verified UI/league availability."],
        ["Three comparable primary checkpoints and completed production horizon","Repeated independent alert cohorts"])
    a=d["benchmark"];q=d["week16"]
    entries["external_benchmark"]=entry("Competitive ESPN validation","prospective_forecast_capture","OUTCOMES_PENDING",["benchmark","week16"],
        dict(week15_matched=a["projection_grade"]["matched"],week15_graded=a["projection_grade"]["graded"],
             week15_grade_status=a["projection_grade"]["status"],week16_frozen=q["predictions_frozen"],week16_status=q["status"],
             week16_grade_count=q["outcomes_graded"]),
        "Keep original forecasts and comparator; grade only once complete, capture fresh locked Week 16 cohort.",
        ["Rescored ESPN raw stats not verified UI. Week 15 expanded evaluation protocol defined after first kickoff without player outcomes; Week 16 protocol predeclared."],
        ["Matched recorded outcomes across independent prospective weeks","Verified comparator scoring definitions and meaningful decision gains"])
    return entries

def validate(entries):
    if len(entries)!=10 or any(e["production_eligible"] or not e["unmet_release_criteria"] for e in entries.values()):raise ValueError("Unexpected registry/release status")
    for name in ("acquisition","trade"):
        m=entries[name]["metrics"]
        if sum(v["attempts"] for v in m["formats"].values())!=m["attempts"]:raise ValueError("Invalid attempt denominator")
    for key,e in entries.items():
        if not e["source_ids"] or not set(e["source_ids"]).issubset(SOURCES):raise ValueError("Missing source evidence")
        if e["evidence_kind"].startswith("prospective") and e["production_eligible"]:raise ValueError("Pending result cannot authorize release")
    if entries["external_benchmark"]["metrics"]["week15_graded"]!=0 or entries["market"]["metrics"]["joint_graded"]!=0:raise ValueError("Pinned registry outcome status differs")
    return True

def extra_archives(root):
    known={p for p,_ in SOURCES.values()}
    patterns=["data/fi_competitive_benchmark/run-*.json","data/fi_week16_protocol/*.json","data/fi_market_followup/observe-*.json","data/fi_market_production/run-*.json"]
    return [dict(path=str(p.relative_to(root)),sha256=sha(p)) for pat in patterns for p in sorted(root.glob(pat)) if str(p.relative_to(root)) not in known]

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    if a.out.exists():raise ValueError("Refusing overwrite")
    d=load(a.root);e=build(d);validate(e)
    result=dict(registry=VERSION,status="RESEARCH_ONLY",source_hashes={k:dict(path=v[0],sha256=v[1]) for k,v in SOURCES.items()},
        capabilities=e,capability_count=len(e),production_eligible_count=0,
        unreviewed_new_prospective_artifacts=extra_archives(a.root),
        release_policy="No pooled accuracy; no automatic promotion from reused results or captured inputs. Independent target outcome, comparable baseline, verified league settings as relevant and explicit review required.",
        next_priorities=["Complete frozen W15 and W16 prospective evaluation and three market checkpoints.",
          "Lock actual league rules and validate read-only roster input.",
          "Design season-long end-to-end simulation with sequential draft, lineups, waiver and trade decisions, no retrospective availability or hindsight; reserve independent evaluation season.",
          "Validate reliable pregame injury/inactive source and distinguish missing scoring records from known inactivity."])
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps(dict(registry=VERSION,capabilities=len(e),source_count=len(SOURCES),production_eligible=0,unreviewed=len(result["unreviewed_new_prospective_artifacts"]),status_counts={k:v["status"] for k,v in e.items()})))
if __name__=="__main__":main()
