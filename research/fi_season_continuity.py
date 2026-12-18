"""FI-SEASON-003: frozen scoring repair, schedule continuity + injury reports.

No future roster information is passed to a forecast. Adjoining weeks are
used only for retrospective outcome reconciliation. Unknowns remain unknown.
"""
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
import fi_season_availability as a
import fi_season_replay as s
from fi_draft_baseline import URL, download, clean

PREV=Path("fi_season_availability")
PREV_MANIFEST=Path("data/fi_draft_research/season-availability-run-50343655444-1.json")
ROLE=Path("fi_draft_role")
ROLE_MANIFEST=Path("data/fi_draft_research/role-run-49859236730-1.json")
OUT=Path("fi_season_continuity")
RAW=OUT/"raw"
TIERS=("recorded","corroborated","status_sensitivity","continuity_bye","dual_report_sensitivity","extended_sensitivity")
CONTRACTED={"ACT","INA","RES","PUP","SUS","DEV","RSN","EXE","E14"}

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def capture_injury(y):
    path=RAW/f"injuries_{y}.csv";url=URL+f"injuries/injuries_{y}.csv"
    try:
        rec=download(url,path);rec.pop("resolved_url",None)
        return y,dict(status="OK",**rec)
    except Exception as ex:return y,dict(status="BLOCKED",url=url,error=type(ex).__name__)

def injury_index(raw,y):
    cols={"season","season_type","week","team","gsis_id","report_status"}
    if not cols.issubset(raw):raise ValueError("Missing injury schema "+str(cols-set(raw)))
    g=raw[raw.season.eq(y)&raw.season_type.eq("REG")&raw.gsis_id.notna()].copy()
    if g.empty or not set(range(1,s.WEEKS+1)).issubset(set(g.week)):raise ValueError("Injury week coverage")
    g["team"]=g.team.map(a.team);g["status"]=g.report_status.fillna("").astype(str).str.strip().str.lower()
    unique=g[["week","gsis_id","team","status"]].drop_duplicates()
    idx={}
    for (w,p),h in unique.groupby(["week","gsis_id"]):
        if len(h)==1:
            r=h.iloc[0];idx[(int(w),str(p))]=(r.team,r.status)
        else:idx[(int(w),str(p))]=(None,"conflict")
    return idx,dict(rows=len(g),unique_keys=len(idx),conflicting=sum(v[1]=="conflict" for v in idx.values()),
                    status_counts=dict(Counter(v[1] for v in idx.values())),
                    timestamps=[c for c in raw if any(x in c.lower() for x in ("date_modified","timestamp","published","updated_at"))])

def roster_data(raw,y,candidates):
    # Retain all rows when measuring club-level completeness; evaluate player
    # continuity only for the IDs present in the frozen starter ledger.
    cols={"season","week","game_type","gsis_id","team","status"}
    if not cols.issubset(raw):raise ValueError("Roster schema")
    g=raw[raw.season.eq(y)&raw.game_type.eq("REG")].copy()
    g["team"]=g.team.map(a.team)
    if g.empty or g.team.isna().any():raise ValueError("Roster team normalization")
    club=g.groupby(["week","team"]).size().to_dict()
    z=g[g.gsis_id.isin(candidates)].copy()
    z["status"]=z.status.fillna("").astype(str).str.strip().str.upper()
    values={}
    for (w,p),h in z[["week","gsis_id","team","status"]].drop_duplicates().groupby(["week","gsis_id"]):
        t=set(h.team);st=set(h.status)
        values[(int(w),str(p))]=(next(iter(t)) if len(t)==1 else None,next(iter(st)) if len(st)==1 else None)
    return values,club

def trades(raw,master):
    cols={"trade_date","pfr_id","pick_season","pick_round","pick_number"}
    if not cols.issubset(raw):raise ValueError("Trade schema")
    x=master[["pfr_id","gsis_id"]].dropna().drop_duplicates()
    x=x[~x.duplicated("pfr_id",False)&~x.duplicated("gsis_id",False)]
    z=raw[raw.pfr_id.notna()&raw[["pick_season","pick_round","pick_number"]].isna().all(axis=1)].copy()
    z=z.merge(x,on="pfr_id",how="left",validate="many_to_one")
    dates=z.trade_date.astype(str)
    z["date"]=pd.to_datetime(dates.where(dates.str.fullmatch(r"\d{4}-\d{2}-\d{2}")),format="%Y-%m-%d",errors="coerce")
    z["date"]=z.date.fillna(pd.to_datetime(dates.where(dates.str.fullmatch(r"\d{8}")),format="%Y%m%d",errors="coerce"))
    result=defaultdict(list)
    for r in z[z.gsis_id.notna()].itertuples():result[str(r.gsis_id)].append(r.date)
    return result,set(x.gsis_id),dict(player_linked_rows=len(z),mapped_rows=int(z.gsis_id.notna().sum()),
             invalid_mapped_dates=int((z.gsis_id.notna()&z.date.isna()).sum()),
             distinct_players=len(result),trade_only_not_full_transactions=True)

def game_dates(raw,y):
    g=raw[raw.season.eq(y)&raw.game_type.eq("REG")].copy()
    dates={}
    for r in g.itertuples():
        for t in (a.team(r.home_team),a.team(r.away_team)):
            dates[(int(r.week),t)]=pd.Timestamp(r.gameday)
    return dates

def continuity(w,p,prior_ev,roster,clubs,dates,cross,events):
    if prior_ev!="unresolved_roster_team":return "not_missing_team",None
    if p not in cross:return "blocked_identity",None
    if (w,p) in roster:return "blocked_current_team_conflict",None
    t,status=roster.get((w-1,p),(None,None))
    t2,status2=roster.get((w+1,p),(None,None))
    if t is None or t!=t2:return "blocked_adjacent_team",None
    if status not in CONTRACTED or status2 not in CONTRACTED:return "blocked_adjacent_status",t
    if (w,t) in dates:return "blocked_not_bye",t
    if (w-1,t) not in dates or (w+1,t) not in dates:return "blocked_adjacent_game",t
    if clubs.get((w,t),0)!=0:return "blocked_club_snapshot_present",t
    # Require adjacent observations for both roster snapshots and games;
    # exclude even possible conflicts in date-qualified linked trade records.
    begin=dates[(w-1,t)];end=dates[(w+1,t)]
    if any(pd.isna(dt) or begin<=dt<=end for dt in events.get(p,[])):
        return "blocked_trade_conflict",t
    return "inferred_bye",t

def out_label(w,p,prior_ev,roster,injury,dates,cross):
    # A report labelled OUT is retrospective evidence, not an official
    # game-day inactive list. Require exact current unique roster team,
    # and independent participation/identity check from the earlier audit.
    t,status=roster.get((w,p),(None,None))
    it,ins=injury.get((w,p),(None,None))
    if ins!="out":return "no_unambiguous_out"
    if p not in cross or t is None or t!=it or (w,t) not in dates:return "out_unmatched_team"
    if prior_ev not in {"roster_status_proxy","unresolved_active_or_other_status","unresolved_team_change"}:
        return "out_participation_or_other_conflict"
    return "out_and_inactive_status" if prior_ev=="roster_status_proxy" else "out_without_inactive_status"

def accept(tier,base,cont,inj):
    if tier=="recorded":return False
    strict=base in a.STRICT
    if tier=="corroborated":return strict
    if tier=="status_sensitivity":return strict or base in a.PROXY
    bye=cont=="inferred_bye"
    if tier=="continuity_bye":return strict or bye
    if tier=="dual_report_sensitivity":return strict or bye or inj=="out_and_inactive_status"
    if tier=="extended_sensitivity":return strict or bye or base in a.PROXY or inj=="out_without_inactive_status"
    raise ValueError(tier)

def assert_exact(t,p,tier):
    orig_t=pd.read_csv(PREV/f"{tier}_weeks.csv")
    orig_p=pd.read_csv(PREV/f"{tier}_paired.csv")
    for new,old,key,cols in [(t,orig_t,a.KEY,["actual","missing","move"]),(p,orig_p,a.PAIR,["delta","changed"])]:
        q=new.merge(old,on=key,validate="one_to_one",suffixes=("_new","_old"))
        if len(q)!=len(new) or len(q)!=len(old):raise ValueError("Frozen baseline key coverage")
        for c in cols:
            if not np.allclose(q[c+"_new"],q[c+"_old"],equal_nan=True,atol=1e-8):
                raise ValueError("Frozen replicate failed "+tier+" "+c)
    return dict(weekly_states=len(t),paired_contrasts=len(p))

def self_test():
    r={(1,"p"):("GB","ACT"),(3,"p"):("GB","ACT"),
       (1,"q"):("GB","ACT"),(3,"q"):("DET","ACT")}
    d={(1,"GB"):pd.Timestamp("2024-09-01"),(3,"GB"):pd.Timestamp("2024-09-15")}
    def c(p,clubs={},events={}):return continuity(2,p,"unresolved_roster_team",r,clubs,d,{"p","q"},events)[0]
    assert c("p")=="inferred_bye" and c("q")=="blocked_adjacent_team"
    assert c("p",{(2,"GB"):1})=="blocked_club_snapshot_present"
    assert c("p",events={"p":[pd.Timestamp("2024-09-08")]})=="blocked_trade_conflict"
    assert c("p",events={"p":[pd.NaT]})=="blocked_trade_conflict"
    assert continuity(2,"p","missing_despite_participation",r,{},d,{"p"},{} )[0]=="not_missing_team"
    assert accept("continuity_bye","unresolved_roster_team","inferred_bye","no_unambiguous_out")
    assert not accept("corroborated","unresolved_roster_team","inferred_bye","no_unambiguous_out")
    assert not accept("dual_report_sensitivity","roster_status_proxy","not_missing_team","no_unambiguous_out")
    assert accept("dual_report_sensitivity","roster_status_proxy","not_missing_team","out_and_inactive_status")
    print("CONTINUITY_TESTS_PASS",flush=True)

def main():
    self_test();RAW.mkdir(parents=True,exist_ok=True)
    previous=json.loads(PREV_MANIFEST.read_text())
    if previous!=json.loads((PREV/"summary.json").read_text()):raise ValueError("Previous manifest mismatch")
    role=json.loads(ROLE_MANIFEST.read_text())
    if role!=json.loads((ROLE/"summary.json").read_text()):raise ValueError("Role manifest mismatch")
    trade_path=ROLE/"trades.csv"
    if digest(trade_path)!=role["receipts"]["trades.csv"]["sha256"]:raise ValueError("Trade digest")
    log=pd.read_csv(a.FROZEN/"rosters.csv",keep_default_na=False)
    evidence=pd.read_csv(PREV/"starter_evidence.csv",dtype={"pid":str})
    if len(evidence)!=10239 or evidence.duplicated(["season","week","pid"]).any():raise ValueError("Old evidence shape")
    old_manifest=json.loads((s.d.OLD/"summary.json").read_text())
    sp=s.d.OLD/"schedule.csv";mp=s.d.OLD/"master.csv"
    a.verify_file(sp,old_manifest);a.verify_file(mp,old_manifest)
    schedule=pd.read_csv(sp,low_memory=False);master=pd.read_csv(mp,low_memory=False)
    events,cross,trade_diag=trades(pd.read_csv(trade_path,low_memory=False),master)
    with ThreadPoolExecutor(max_workers=6) as pool:
        receipts=dict(pool.map(capture_injury,range(2018,2026)))
    actuals={tier:{} for tier in TIERS};audit=[];rows=[]
    for y in range(2018,2026):
        prev=next(q for q in previous["sources"] if q["season"]==y)
        for kind in ("roster","snap"):
            path=PREV/"raw"/f"{kind}_{y}.csv"
            if prev[kind]["status"]!="OK" or digest(path)!=prev[kind]["sha256"]:raise ValueError("Prior source receipt mismatch")
        ey=evidence[evidence.season.eq(y)]
        roster,club=roster_data(pd.read_csv(PREV/"raw"/f"roster_{y}.csv",low_memory=False),y,set(ey.pid))
        games=a.schedule_index(schedule,y);dates=game_dates(schedule,y)
        if set(games)!=set(dates):raise ValueError("Mismatch schedule/date joins")
        byes={(w,t) for w in range(1,s.WEEKS+1) for t in a.TEAMS if (w,t) not in games}
        absent_byes=sum(club.get(key,0)==0 for key in byes)
        absent_played=sum(club.get(key,0)==0 for key in games if key[0]<=s.WEEKS)
        rec=receipts[y];injury={}
        if rec["status"]=="OK":
            try:injury,info=injury_index(pd.read_csv(RAW/f"injuries_{y}.csv",low_memory=False),y);rec["audit"]=info
            except ValueError as ex:rec["status"]="BLOCKED_SCHEMA";rec["error"]=str(ex)
        weekly=s.load_weeks(y)
        for w in range(1,s.WEEKS+1):
            out={str(r.player_id):float(r.fantasy_points_ppr) for r in weekly[weekly.week.eq(w)].itertuples()}
            for tier in TIERS:actuals[tier][(y,w)]=dict(out)
            selected=set()
            for st in log.loc[log.season.eq(y)&log.week.eq(w),"starters"]:selected.update(st.split("|"))
            q=ey[ey.week.eq(w)]
            if set(q.pid)!=selected:raise ValueError("Previous evidence universe mismatch")
            for r in q.itertuples():
                observed=r.pid in out
                if observed!=bool(r.observed) or (observed and not np.isclose(out[r.pid],r.recorded)):raise ValueError("Recorded outcome mismatch")
                cont,t=continuity(w,r.pid,r.evidence,roster,club,dates,cross,events)
                inj=out_label(w,r.pid,r.evidence,roster,injury,dates,cross)
                # Run a separate contradiction check on *all* chosen rows.
                # Recorded outcome always takes precedence.
                for tier in TIERS:
                    if not observed and accept(tier,r.evidence,cont,inj):
                        actuals[tier][(y,w)][r.pid]=0.
                rows.append(dict(season=y,week=w,pid=r.pid,recorded=r.recorded,observed=observed,previous_evidence=r.evidence,
                                 continuity=cont,inferred_team=t,injury=inj))
        audit.append(dict(season=y,bye_team_weeks=len(byes),bye_club_missing=absent_byes,
                          played_club_missing=absent_played,injury=rec))
        print("CONTINUITY_SOURCE",y,absent_byes,len(byes),absent_played,rec["status"],flush=True)
    z=pd.DataFrame(rows);z.to_csv(OUT/"continuity_evidence.csv",index=False)
    missing=z[~z.observed]
    # No score override; report conflicts if a recorded nonzero row would
    # otherwise be accepted as zero in any new tier.
    conflicts={}
    for tier in TIERS:
        q=z[z.observed & z.recorded.abs().gt(1e-8)]
        conflicts[tier]=sum(accept(tier,r.previous_evidence,r.continuity,r.injury) for r in q.itertuples())
    results={};replays={}
    for tier in TIERS:
        t,p=a.compare(log,actuals[tier])
        if tier in ("recorded","corroborated","status_sensitivity"):replays[tier]=assert_exact(t,p,tier)
        r,c,coverage=s.summarize(t,p)
        t.to_csv(OUT/f"{tier}_weeks.csv",index=False);p.to_csv(OUT/f"{tier}_paired.csv",index=False)
        results[tier]=dict(comparisons=r,common_weeks=c,coverage=coverage)
    report=clean(dict(experiment="FI-SEASON-003",status="EXPLORATORY_SCORING_RECONCILIATION",
        original_run=50342360996,previous_run=50343655444,previous_artifact=17247299929,
        frozen_replays=replays,unique_missing=len(missing),
        continuity_counts=missing.continuity.value_counts().to_dict(),
        unresolved_team_continuity=missing[missing.previous_evidence.eq("unresolved_roster_team")].continuity.value_counts().to_dict(),
        inferred_byes_by_year=missing[missing.continuity.eq("inferred_bye")].groupby("season").size().to_dict(),
        injury_counts=missing.injury.value_counts().to_dict(),
        contradictory_nonzero=conflicts,source_audit=audit,trade_audit=trade_diag,tiers=results,
        limits=["Inferred bye is distinct from prior corroborated tier; requires team absent from current roster snapshot, contracted same team on both flanks, schedule bye, identity crosswalk, no prior matched participation, and no mapped trade in bracket.",
          "Adjacent future week used solely for retrospective scores, never model inputs. Trade archive excludes cuts/signings; cannot prove uninterrupted membership.",
          "OUT reports are retrospective and lack verified official game-day inactivity or pregame timestamp; dual-report and extended tiers are sensitivity only.",
          "No missing actual automatically zero, no override published score, frozen decisions unchanged.",
          "No championship, ESPN or production superiority claim."]))
    (OUT/"summary.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("SUMMARY",json.dumps({k:report[k] for k in ("frozen_replays","unresolved_team_continuity","injury_counts","contradictory_nonzero")}),flush=True)
    for tier,t in results.items():print("COMMON",tier,json.dumps(t["common_weeks"]),flush=True)

if __name__=="__main__":main()
