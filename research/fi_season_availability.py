"""FI-SEASON-002: frozen decisions, audited outcome completion only.

Retrospective roster/schedule evidence does not become a pregame feature.
Roster-status zero is an explicit sensitivity analysis, never official DNP.
"""
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_replay as s
from fi_draft_baseline import URL, download, clean

FROZEN=Path("fi_season_replay")
OUT=Path("fi_season_availability")
RAW=OUT/"raw"
ORIGINAL=Path("data/fi_draft_research/season-run-50342360996-1.json")
KEY=["season","format","seat","arm","week"]
PAIR=["season","format","seat","arm","reference","week"]
TIERS=("recorded","corroborated","status_sensitivity")
INACTIVE={"INA","RES","PUP","SUS"}
ALIASES={"GNB":"GB","KAN":"KC","NWE":"NE","NOR":"NO","SFO":"SF","TAM":"TB","SD":"LAC","SDG":"LAC","STL":"LA","LAR":"LA","OAK":"LV","JAC":"JAX","WSH":"WAS","WFT":"WAS","LVR":"LV","RAI":"LV","RAM":"LA","SDC":"LAC","CLT":"IND","HTX":"HOU","OTI":"TEN"}
TEAMS=set("ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split())
STRICT={"corroborated_team_bye","explicit_zero_all_snaps"}
PROXY={"roster_status_proxy"}
def team(v):
    if not isinstance(v,str):return None
    t=ALIASES.get(v.strip().upper(),v.strip().upper())
    return t if t in TEAMS else None

def verify_file(path,manifest):
    expected=manifest["receipts"][path.name]["sha256"]
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError("Archive digest mismatch "+str(path))

def retrieve(y,kind):
    rel={"roster":f"weekly_rosters/roster_weekly_{y}.csv","snap":f"snap_counts/snap_counts_{y}.csv"}[kind]
    path=RAW/f"{kind}_{y}.csv"
    try:
        rec=download(URL+rel,path)
        rec.pop("resolved_url",None)
        return (y,kind),dict(status="OK",**rec)
    except Exception as ex:
        return (y,kind),dict(status="BLOCKED",error=type(ex).__name__,url=URL+rel)

def schedule_index(raw,y):
    g=raw[raw.season.eq(y)&raw.game_type.eq("REG")].copy()
    if g.empty or g[["home_score","away_score"]].isna().any().any() or g.game_id.duplicated().any():
        raise ValueError(f"Incomplete schedule {y}")
    g["h"]=g.home_team.map(team);g["a"]=g.away_team.map(team)
    if set(g.h)|set(g.a)!=TEAMS:raise ValueError("Unknown teams")
    games={}
    for r in g.itertuples():
        for t in [r.h,r.a]:
            key=(int(r.week),t)
            if key in games:raise ValueError("Duplicate team week")
            games[key]=str(r.game_id)
    # All 32 teams have exactly 16 or 17 completed games, no double weeks.
    counts=Counter(t for w,t in games)
    # 2022 BUF/CIN cancelled; fail closed for their absent week based on
    # the schedule archive. Evaluation weeks 1–14 are unaffected.
    expected=16 if y<=2020 else 17
    if any(n!=expected and not (y==2022 and t in {"BUF","CIN"} and n==16) for t,n in counts.items()):
        raise ValueError(f"Schedule team coverage {y}: {counts}")
    if set(range(1,s.WEEKS+1))-set(w for w,t in games):raise ValueError("Missing replay week")
    return games

def roster_index(raw,y):
    cols={"season","week","game_type","gsis_id","team","status"}
    if not cols.issubset(raw):raise ValueError("Roster schema "+str(cols-set(raw)))
    g=raw[raw.season.eq(y)&raw.game_type.eq("REG")&raw.gsis_id.notna()].copy()
    if g.empty or not set(range(1,s.WEEKS+1)).issubset(set(g.week)):raise ValueError("Roster coverage")
    g["team"]=g.team.map(team)
    g["status"]=g.status.fillna("").astype(str).str.strip().str.upper()
    out={}
    for (w,p),h in g.groupby(["week","gsis_id"]):
        teams=set(h.team); statuses=set(h.status)
        out[(int(w),str(p))]=(next(iter(teams)) if len(teams)==1 else None,
                                next(iter(statuses)) if len(statuses)==1 else None)
    return out,dict(rows=len(g),keys=len(out),ambiguous_team=sum(t is None for t,_ in out.values()),
                    ambiguous_status=sum(a is None for _,a in out.values()),status_counts=g.status.value_counts().to_dict())

def snap_index(raw,master,y,games):
    cols={"season","week","game_type","pfr_player_id","team","game_id","offense_snaps","defense_snaps","st_snaps"}
    if not cols.issubset(raw):raise ValueError("Snap schema")
    g=raw[raw.season.eq(y)&raw.game_type.eq("REG")].copy()
    if g.empty or not set(range(1,s.WEEKS+1)).issubset(set(g.week)):raise ValueError("Snap coverage")
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    cross=set(x.gsis_id)
    g=g.merge(x,left_on="pfr_player_id",right_on="pfr_id",how="left",validate="many_to_one")
    g=g[g.gsis_id.notna()].copy()
    g["team"]=g.team.map(team)
    for c in ["offense_snaps","defense_snaps","st_snaps"]:g[c]=pd.to_numeric(g[c],errors="coerce")
    out={}
    for (w,p),h in g.groupby(["week","gsis_id"]):
        if len(h)!=1:
            out[(int(w),str(p))]="ambiguous_snap"
            continue
        r=h.iloc[0]; a=r[["offense_snaps","defense_snaps","st_snaps"]].to_numpy(float)
        if not np.isfinite(a).all() or (a<0).any() or games.get((int(w),r.team))!=r.game_id:
            out[(int(w),str(p))]="invalid_snap"
        elif a.sum()>0:out[(int(w),str(p))]="positive_snap"
        else:out[(int(w),str(p))]="zero_snap"
    return out,cross,dict(mapped_rows=len(g),keys=len(out),snap_counts=dict(Counter(out.values())),crosswalk=len(cross))

def evidence(w,p,roster,snaps,cross,games,snap_available):
    if p.startswith("unmapped-adp:"):return "unresolved_identity"
    snap=snaps.get((w,p))
    if snap=="positive_snap":return "missing_despite_participation"
    if snap=="zero_snap":return "explicit_zero_all_snaps"
    if snap is not None:return "unresolved_"+snap
    t,status=roster.get((w,p),(None,None))
    if t is None:return "unresolved_roster_team"
    # Require a current unique roster club and corroboration by at least
    # one immediately adjacent weekly snapshot. Retrospective scoring only.
    adjacent=any(roster.get((v,p),(None,None))[0]==t for v in [w-1,w+1])
    if not adjacent:return "unresolved_team_change"
    if (w,t) not in games:
        # A complete game schedule plus current/adjacent roster agreement.
        # Don't accept if the snap feed or crosswalk is unavailable.
        return "corroborated_team_bye" if snap_available and p in cross else "unresolved_bye_without_snap_check"
    if status in INACTIVE and snap_available and p in cross:
        return "roster_status_proxy"
    return "unresolved_active_or_other_status"

def load_aux(y,receipts,master,games):
    audit={}
    roster={};snaps={};cross=set();snap_available=False
    for kind in ["roster","snap"]:
        rec=receipts[(y,kind)]
        audit[kind]=dict(rec)
        if rec["status"]!="OK":continue
        try:
            raw=pd.read_csv(RAW/f"{kind}_{y}.csv",low_memory=False)
            if kind=="roster":roster,details=roster_index(raw,y)
            else:
                snaps,cross,details=snap_index(raw,master,y,games)
                snap_available=True
            audit[kind]["audit"]=details
        except ValueError as ex:
            audit[kind]["status"]="BLOCKED_SCHEMA"
            audit[kind]["error"]=str(ex)
    return roster,snaps,cross,snap_available,audit

def compare(log,actuals):
    trials=[];pairs=[]
    for k,g in log.groupby(["season","format","seat","week"],sort=False):
        y,fmt,seat,w=k;out=actuals[(int(y),int(w))]
        lineups={r.arm:r.starters.split("|") for r in g.itertuples()}
        if set(lineups)!=set(s.ARMS):raise ValueError("Missing arm")
        for r in g.itertuples():
            chosen=lineups[r.arm]
            if len(chosen)!=len(set(chosen)) or not set(chosen).issubset(r.roster.split("|")):
                raise ValueError("Bad frozen roster")
            missing=sum(i not in out for i in chosen)
            trials.append(dict(season=y,format=fmt,seat=seat,week=w,arm=r.arm,missing=missing,
                               actual=sum(out[i] for i in chosen) if missing==0 else np.nan,move=int(bool(r.add))))
        for a,b in s.COMPARISONS:
            pairs.append(dict(season=y,format=fmt,seat=seat,week=w,arm=a,reference=b,
                delta=s.paired_delta(lineups[a],lineups[b],out),changed=set(lineups[a])!=set(lineups[b])))
    return pd.DataFrame(trials),pd.DataFrame(pairs)

def verify_original(t,p):
    orig_t=pd.read_csv(FROZEN/"weeks.csv")
    orig_p=pd.read_csv(FROZEN/"paired.csv")
    for a,b,key,cols in [(t,orig_t,KEY,["actual","missing","move"]),(p,orig_p,PAIR,["delta","changed"])]:
        if a.duplicated(key).any() or b.duplicated(key).any():raise ValueError("Duplicate source decision keys")
        x=a.merge(b,on=key,validate="one_to_one",suffixes=("_new","_old"))
        if len(x)!=len(a) or len(x)!=len(b):raise ValueError("Original decision coverage mismatch")
        for c in cols:
            if not np.allclose(x[c+"_new"],x[c+"_old"],equal_nan=True,atol=1e-8):raise ValueError("Frozen outcome mismatch "+c)
    assert len(t)==11200 and len(p)==13440
    return dict(weekly_states=len(t),paired_contrasts=len(p))

def self_test():
    games={(2,"GB"):"g",(2,"DET"):"g"}
    roster={(1,"bye"):("KC","ACT"),(2,"bye"):("KC","ACT"),
            (1,"out"):("GB","INA"),(2,"out"):("GB","INA"),
            (1,"active"):("GB","ACT"),(2,"active"):("GB","ACT"),
            (2,"change"):("KC","ACT")}
    snaps={(2,"played"):"positive_snap",(2,"zero"):"zero_snap",(2,"bad"):"ambiguous_snap"}
    def e(p):return evidence(2,p,roster,snaps,{"bye","out","active","change"},games,True)
    assert e("bye")=="corroborated_team_bye" and e("out")=="roster_status_proxy"
    assert e("played")=="missing_despite_participation" and e("zero")=="explicit_zero_all_snaps"
    assert e("active")=="unresolved_active_or_other_status" and e("change")=="unresolved_team_change"
    assert e("unmapped-adp:7")=="unresolved_identity" and e("bad")=="unresolved_ambiguous_snap"
    assert evidence(2,"out",roster,snaps,{"out"},games,False)!="roster_status_proxy"
    print("AVAILABILITY_EVIDENCE_TESTS_PASS",flush=True)

def main():
    self_test();RAW.mkdir(parents=True,exist_ok=True)
    orig=json.loads(ORIGINAL.read_text())
    if orig!=json.loads((FROZEN/"summary.json").read_text()):raise ValueError("Frozen source manifest mismatch")
    log=pd.read_csv(FROZEN/"rosters.csv",keep_default_na=False)
    if len(log)!=11200 or log.duplicated(KEY).any():raise ValueError("Frozen log coverage")
    manifest=json.loads((s.d.OLD/"summary.json").read_text())
    sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv"
    verify_file(sp,manifest);verify_file(mp,manifest)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    # Capture additional retrospective evidence independently; no decisions regenerated.
    with ThreadPoolExecutor(max_workers=6) as pool:
        f=[pool.submit(retrieve,y,k) for y in range(2018,2026) for k in ("roster","snap")]
        receipts=dict(x.result() for x in f)
    actuals={tier:{} for tier in TIERS}; rows=[];audits=[]
    for y in range(2018,2026):
        weekly=s.load_weeks(y)
        game=schedule_index(schedule,y)
        roster,snaps,cross,sa,audit=load_aux(y,receipts,master,game)
        audits.append(dict(season=y,**audit))
        for w in range(1,s.WEEKS+1):
            out={str(r.player_id):float(r.fantasy_points_ppr) for r in weekly[weekly.week.eq(w)].itertuples()}
            for tier in TIERS:actuals[tier][(y,w)]=dict(out)
            chosen=set()
            for st in log.loc[log.season.eq(y)&log.week.eq(w),"starters"]:
                chosen.update(st.split("|"))
            for p in sorted(chosen):
                ev=evidence(w,p,roster,snaps,cross,game,sa)
                observed=p in out
                if not observed:
                    if ev in STRICT:
                        actuals["corroborated"][(y,w)][p]=0.
                        actuals["status_sensitivity"][(y,w)][p]=0.
                    elif ev in PROXY:actuals["status_sensitivity"][(y,w)][p]=0.
                rows.append(dict(season=y,week=w,pid=p,observed=observed,recorded=out.get(p,np.nan),
                                 evidence=ev,corroborated=(observed or ev in STRICT),
                                 sensitivity=(observed or ev in STRICT|PROXY)))
        print("AVAILABILITY_SOURCE",y,{k:v["status"] for k,v in audit.items()},flush=True)
    evidence_rows=pd.DataFrame(rows)
    evidence_rows.to_csv(OUT/"starter_evidence.csv",index=False)
    results={};replay=None
    for tier in TIERS:
        t,p=compare(log,actuals[tier])
        if tier=="recorded":replay=verify_original(t,p)
        r,c,coverage=s.summarize(t,p)
        t.to_csv(OUT/f"{tier}_weeks.csv",index=False);p.to_csv(OUT/f"{tier}_paired.csv",index=False)
        results[tier]=dict(comparisons=r,common_weeks=c,coverage=coverage)
    missing=evidence_rows[~evidence_rows.observed]
    contradictions=evidence_rows[evidence_rows.observed & evidence_rows.evidence.isin(STRICT|PROXY)]
    # Evidence classification is run on recorded candidates too; known records
    # always take precedence, allowing an explicit contradiction diagnostic.
    observed_nonzero=contradictions[contradictions.recorded.abs().gt(1e-8)]
    report=clean(dict(experiment="FI-SEASON-002",status="EXPLORATORY_OUTCOME_COMPLETION_ONLY",
        source_run=50342360996,source_artifact=17246398173,replay=replay,decisions_unchanged=True,
        evidence_unique_player_weeks=len(evidence_rows),missing_unique_player_weeks=len(missing),
        missing_evidence_counts=missing.evidence.value_counts().to_dict(),
        recorded_zero_label_conflicts=contradictions.evidence.value_counts().to_dict(),
        recorded_nonzero_label_conflicts=observed_nonzero.evidence.value_counts().to_dict(),
        sources=audits,tiers=results,
        limitations=["Scoring only: original roster, lineup and waiver decisions unchanged, no added pregame inputs.",
         "Corroborated bye uses current unique roster club, immediately adjacent agreement, completed schedule and no matched snap row; does not establish official inactive list.",
         "Explicit all-zero offensive, defensive and special-teams snap row requires matching completed scheduled game.",
         "Status proxy INA/RES/PUP/SUS with no matched snap and corroborated team is sensitivity only; snapshot publication and official active/inactive timing unverified.",
         "Positive snaps without PPR row remain unresolved; missing data never automatically zero.",
         "Historical identity and source updates retrospective; source failures blocked, no production promotion."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("RESULT",json.dumps({k:report[k] for k in ["replay","missing_unique_player_weeks","missing_evidence_counts","recorded_nonzero_label_conflicts"]}),flush=True)
    for tier,v in report["tiers"].items():
        print("COMMON",tier,json.dumps(v["common_weeks"]),flush=True)

if __name__=="__main__":main()
