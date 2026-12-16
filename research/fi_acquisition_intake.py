"""FI-ACQ-002: read-only local user roster intake against a frozen waiver artifact.

No league access or transaction execution. Refuse incomplete user skill roster,
unverified player IDs, stale lists, or post-cutoff evaluation. Never publish
private input or result to the research repository automatically.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import fi_acquisition as acq
import fi_waiver_capture as cap
import fi_waiver_breakouts as w

FILES=("schedule.csv","player_week.csv","players_master.csv","espn_market_raw.json")


def verified_board(root,asof):
    path=root/"frozen.json"
    s=json.loads(path.read_text());m=s["manifest"]
    if m["experiment"]!="FI-WAIVER-003" or m["horizon_weeks"]!=3:raise ValueError("Require frozen three-week waiver source")
    frozen=cap.utc(m["frozen_at_utc"]);cutoff=cap.utc(m["pre_first_game_cutoff_utc"])
    t=cap.utc(asof)
    if not frozen<=t<cutoff or t-frozen>pd.Timedelta(hours=36):raise ValueError("Frozen source stale or target already started")
    for name in FILES:
        p=root/"raw"/name;receipt=m["source_receipts"][name]
        if hashlib.sha256(p.read_bytes()).hexdigest()!=receipt["sha256"] or cap.utc(receipt["received_at_utc"])>frozen:
            raise ValueError("Source receipt mismatch: "+name)
    sched=pd.read_csv(root/"raw"/"schedule.csv",low_memory=False)
    if cap.schedule_gate(sched,m["season"],m["week"],m["end_week"],t)!=cutoff:raise ValueError("Schedule cutoff mismatch")
    raw=pd.read_csv(root/"raw"/"player_week.csv",low_memory=False)
    p=w.player_rows(raw,m["season"])
    h=acq.histories(p[p.week.lt(m["week"])],m["week"])
    master=pd.read_csv(root/"raw"/"players_master.csv",low_memory=False)
    identity=cap.ids(master)
    market,_=cap.parse_market(json.loads((root/"raw"/"espn_market_raw.json").read_text()))
    verified={}
    stale=[]
    for i,r in h.iterrows():
        eid=identity.get(r.player_id)
        q=market.get(eid)
        if q is None or q["market_position"]!=r.position or q["market_team"]!=cap.ALIASES.get(r.team,r.team):
            stale.append(r.player_id);continue
        if eid in verified:raise ValueError("Ambiguous verified provider ID")
        verified[int(eid)]=int(i)
    return s,sched,h,verified,dict(source_frozen_at_utc=frozen.isoformat(),first_game_cutoff_utc=cutoff.isoformat(),
        source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),eligible_skill_players=len(h),verified_provider_ids=len(verified),unverified=len(stale))


def evaluate(source,sched,h,verified,league,asof):
    m=source["manifest"];t=cap.utc(asof)
    if league.get("season")!=m["season"] or league.get("week")!=m["week"]:raise ValueError("Wrong league season/week")
    observed=cap.utc(league["observed_at_utc"])
    if observed>t or t-observed>pd.Timedelta(hours=2) or observed>=cap.utc(m["pre_first_game_cutoff_utc"]):
        raise ValueError("User availability is stale, future-dated, or too late")
    if league.get("full_skill_roster_confirmed") is not True:raise ValueError("Complete RB/WR/TE roster required")
    name=league["format"]
    if name not in acq.FORMATS:raise ValueError("Unsupported league format")
    fmt={**acq.FORMATS[name]}
    entries=league.get("players")
    if not isinstance(entries,list) or not entries:raise ValueError("Player list required")
    eseen=set();owned=[];protect=[];available=set();claims=set();unmatched=[]
    for row in entries:
        eid=row.get("espn_id");status=row.get("status")
        if not isinstance(eid,int) or isinstance(eid,bool) or eid<=0 or eid in eseen or status not in cap.STATUSES:raise ValueError("Invalid or duplicate player entry")
        eseen.add(eid)
        if not isinstance(row.get("protected",False),bool) or (row.get("protected",False) and status!="rostered_self"):
            raise ValueError("Only owned players can be protected")
        i=verified.get(eid)
        if i is None:
            if status=="rostered_self":raise ValueError("Owned player unresolved; do not evaluate incomplete roster")
            unmatched.append(eid);continue
        if status=="rostered_self":
            owned.append(i)
            if row.get("protected",False):protect.append(i)
        elif status=="free_agent":available.add(i)
        elif status=="on_waivers":claims.add(i)
    # Skill-only bench size is derived from complete reported roster; QB/K/DST
    # omitted and may never be selected as drop targets by this version.
    fmt["bench"]=len(owned)-sum(fmt["required"].values())-fmt["flex"]
    if fmt["bench"]<0 or fmt["bench"]>8:raise ValueError("Invalid reported skill roster size")
    b=acq.board(h,sched[sched.season.eq(m["season"])&sched.game_type.eq("REG")],m["week"],fmt)
    if not acq.legal(owned,b,fmt):raise ValueError("Reported skill roster cannot fill required slots")
    def view(i):
        return None if i is None else dict(player_id=b.ids[i],name=b.names[i],position=b.positions[i],projected_index=float(b.proj[i]))
    out=[]
    for status,pool in [("user_reported_free_agent",available),("user_reported_waiver_claim",claims)]:
        decisions,diag=acq.moves(b,fmt,owned,pool,protect)
        row=decisions["roster_value"]
        out.append(dict(pool=status,reported_eligible=len(pool),diagnostics=diag,action="HOLD" if row["add"] is None else "REVIEW_SWAP",
                       add=view(row["add"]),drop=view(row["drop"]),projected_three_week_normal_gain=row["normal"],
                       projected_depth_stress_gain=row["depth"],projected_utility_gain=row["value"]))
    return dict(status="USER_REPORTED_LEAGUE_RESEARCH_ONLY",format=name,skill_owned=len(owned),skill_bench=fmt["bench"],
        user_observed_at_utc=observed.isoformat(),unmatched_nonowned=len(unmatched),decisions=out,
        limitations=["User-reported snapshot, not verified platform roster transaction. No acquisition or claim executed.",
                     "Skill only; protected starter and user flags honored; unresolved owned ID blocks decision.",
                     "No injury news, FAAB, claim probability, keeper, or trade cost priced. Projections uncalibrated and experimental."])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--artifact",type=Path,required=True)
    p.add_argument("--league-file",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    t=cap.now()
    s,sc,h,v,diag=verified_board(args.artifact,t)
    result=dict(experiment="FI-ACQ-002",created_at_utc=t.isoformat(),source=diag,
        status="READY_FOR_USER_ROSTER" if not args.league_file else "USER_REPORTED_LEAGUE_RESEARCH_ONLY")
    if args.league_file:result["league"]=evaluate(s,sc,h,v,json.loads(args.league_file.read_text()),t)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps(result,allow_nan=False))

if __name__=="__main__":main()
