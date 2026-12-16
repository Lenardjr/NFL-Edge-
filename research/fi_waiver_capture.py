"""FI-WAIVER-003: timestamped public ownership capture and league availability intake.

Research only. ESPN JSON endpoint undocumented; no account access or cookies.
Global percentOwned is NOT proof of availability in any specific league.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode,urlparse
from urllib.request import Request,urlopen
import numpy as np
import pandas as pd
import fi_waiver_breakouts as w

ROOT=Path("fi_waiver_forward")
TEAM={1:"ATL",2:"BUF",3:"CHI",4:"CIN",5:"CLE",6:"DAL",7:"DEN",8:"DET",9:"GB",10:"TEN",11:"IND",12:"KC",13:"LV",14:"LA",15:"MIA",16:"MIN",17:"NE",18:"NO",19:"NYG",20:"NYJ",21:"PHI",22:"ARI",23:"PIT",24:"LAC",25:"SF",26:"SEA",27:"TB",28:"WAS",29:"CAR",30:"JAX",33:"BAL",34:"HOU"}
POS={2:"RB",3:"WR",4:"TE"}
ALIASES={"JAC":"JAX","WSH":"WAS","LAR":"LA","OAK":"LV","SD":"LAC","STL":"LA"}
MODELS=("opportunity","recent_points")
STATUSES={"free_agent","on_waivers","rostered_self","rostered_other","unknown"}
MARKET_MAX=30.
LEAD=pd.Timedelta(minutes=15)


def now():return datetime.now(timezone.utc)
def utc(v):
    t=pd.Timestamp(v)
    if pd.isna(t) or t.tzinfo is None:raise ValueError("Timezone required")
    return t.tz_convert("UTC")


def get(url,path,headers=None,allowed=None):
    started=now()
    with urlopen(Request(url,headers={"User-Agent":"NFL-Edge-FI research","Accept":"application/json, text/csv, */*",**(headers or {})}),timeout=90) as r:
        payload=r.read(80_000_001)
        destination=urlparse(r.geturl())
        if allowed and destination.hostname not in allowed:raise ValueError("Unexpected response host")
    received=now()
    if len(payload)>80_000_000:raise ValueError("Source too large")
    path.write_bytes(payload)
    return dict(url=url,received_at_utc=received.isoformat(),started_at_utc=started.isoformat(),sha256=hashlib.sha256(payload).hexdigest(),bytes=len(payload))


def read_sources(root,season):
    receipts={}
    def read(name,relative):
        path=root/name
        receipts[name]=get(w.URL+relative,path)
        return pd.read_csv(path,low_memory=False)
    schedule=read("schedule.csv","schedules/games.csv")
    stats=read("player_week.csv",f"stats_player/stats_player_week_{season}.csv")
    master=read("players_master.csv","players/players.csv")
    snaps=read("snap_counts.csv",f"snap_counts/snap_counts_{season}.csv")
    return schedule,stats,master,snaps,receipts


def schedule_gate(schedule,season,week,end,asof):
    if not 5<=week<=end<=18 or end-week+1 not in (2,3):raise ValueError("Invalid 2-3 week target")
    s=schedule[schedule.season.eq(season)&schedule.game_type.eq("REG")].copy()
    date=s.gameday.astype(str)+" "+s.gametime.astype(str)
    s["kickoff_utc"]=pd.to_datetime(date,format="%Y-%m-%d %H:%M",errors="coerce").dt.tz_localize("America/New_York",ambiguous="raise",nonexistent="raise").dt.tz_convert("UTC")
    prior=s[s.week.between(week-4,week-1)]
    for j in range(week-4,week):
        g=prior[prior.week.eq(j)]
        if g.empty or g.kickoff_utc.isna().any() or g[["home_score","away_score"]].isna().any().any():raise ValueError(f"Incomplete prior NFL week {j}")
    if utc(asof)<prior.kickoff_utc.max()+pd.Timedelta(hours=12):raise ValueError("Prior-week scoring freshness buffer not met")
    games=s[s.week.eq(week)]
    if games.empty or games.kickoff_utc.isna().any() or games[["home_score","away_score"]].notna().any().any():raise ValueError("Target week already started or absent")
    cutoff=games.kickoff_utc.min()-LEAD
    if utc(asof)>=cutoff:raise ValueError("No freeze: first target-week kickoff too close or past")
    for j in range(week,end+1):
        if s[s.week.eq(j)].empty:raise ValueError("Target schedule missing")
    return cutoff


def ids(master):
    x=master[["gsis_id","espn_id"]].dropna().copy()
    x["espn_id"]=pd.to_numeric(x.espn_id,errors="coerce")
    x=x[x.espn_id.notna()&x.espn_id.gt(0)&x.espn_id.mod(1).eq(0)].copy()
    x["espn_id"]=x.espn_id.astype(int)
    x=x.drop_duplicates()
    x=x[~x.duplicated("espn_id",False)&~x.duplicated("gsis_id",False)]
    return dict(zip(x.gsis_id,x.espn_id))


def get_market(root,season,week):
    url=f"https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/players?"+urlencode({"scoringPeriodId":week,"view":"kona_player_info"})
    filt={"players":{"limit":1600,"filterSlotIds":{"value":[2,4,6,23]}}}
    path=root/"espn_market_raw.json"
    r=get(url,path,headers={"Accept":"application/json","X-Fantasy-Filter":json.dumps(filt,separators=(",",":"))},allowed={"lm-api-reads.fantasy.espn.com","fantasy.espn.com"})
    r["request_filter"]=filt
    return json.loads(path.read_text()),r


def real_number(v,lo,hi):
    return float(v) if isinstance(v,(int,float)) and not isinstance(v,bool) and np.isfinite(v) and lo<=v<=hi else None


def parse_market(payload):
    data=payload if isinstance(payload,list) else payload.get("players") if isinstance(payload,dict) else None
    if not isinstance(data,list):raise ValueError("Unexpected market schema")
    rows={};dups=set();missing=0
    for row in data:
        if not isinstance(row,dict):continue
        p=row.get("player",row)
        if not isinstance(p,dict) or not isinstance(p.get("id"),int) or isinstance(p.get("id"),bool):continue
        i=p["id"]
        if i in rows:dups.add(i)
        own=p.get("ownership")
        if not isinstance(own,dict):own=row.get("ownership")
        if not isinstance(own,dict):own={}
        pct=real_number(own.get("percentOwned"),0,100)
        if pct is None:missing+=1
        rows[i]=dict(espn_id=i,espn_name=p.get("fullName"),market_position=POS.get(p.get("defaultPositionId")),market_team=TEAM.get(p.get("proTeamId")),
                     percent_owned=pct,percent_started=real_number(own.get("percentStarted"),0,100),
                     percent_change=real_number(own.get("percentChange"),-100,100))
    rows={i:r for i,r in rows.items() if i not in dups}
    diag=dict(returned=len(data),unique_ids=len(rows),duplicates=len(dups),invalid_or_missing_percent_owned=missing,
              valid_skill_percent_owned=sum(r["market_position"] in w.POSITIONS and r["percent_owned"] is not None for r in rows.values()))
    return rows,diag


def attach_market(f,master,payload):
    market,diag=parse_market(payload);mapping=ids(master)
    out=[]
    for r in f.to_dict("records"):
        eid=mapping.get(r["player_id"])
        r.update(espn_id=int(eid) if eid is not None else None,market_status="unmapped_identity",
                 percent_owned=None,percent_started=None,percent_change=None)
        if eid is not None:
            p=market.get(eid)
            if p is None:r["market_status"]="not_returned"
            elif p["market_position"]!=r["position"] or p["market_team"]!=ALIASES.get(r["team"],r["team"]):r["market_status"]="team_or_position_mismatch"
            elif p["percent_owned"] is None:r["market_status"]="missing_or_invalid_percent_owned"
            else:
                r["market_status"]="matched"
                r.update({k:p[k] for k in ("percent_owned","percent_started","percent_change")})
        out.append(r)
    z=pd.DataFrame(out)
    return z,diag


def manual_intake(z,raw,season,week,freeze,cutoff):
    # Caller-provided observations, not platform-authoritative data. No
    # league ID, owner details or credential required/stored.
    if not isinstance(raw,dict) or raw.get("season")!=season or raw.get("week")!=week:raise ValueError("League season/week mismatch")
    observed=utc(raw["observed_at_utc"])
    if observed>utc(freeze) or utc(freeze)-observed>pd.Timedelta(hours=2) or observed>=cutoff:
        raise ValueError("League list stale, future-dated or after cutoff")
    rows=raw.get("players")
    if not isinstance(rows,list) or not rows:raise ValueError("League list empty")
    seen={}
    for r in rows:
        if not isinstance(r,dict) or not isinstance(r.get("espn_id"),int) or isinstance(r.get("espn_id"),bool) or r["espn_id"]<=0 or r.get("status") not in STATUSES:
            raise ValueError("Invalid league player record")
        eid=r["espn_id"]
        if eid in seen:raise ValueError("Duplicate league player record")
        seen[eid]=r["status"]
    q=z.copy()
    q["league_status"]=q.espn_id.map(seen).fillna("unknown")
    return q,dict(source="user_reported_availability",observed_at_utc=observed.isoformat(),
                  listed=len(seen),matched=int(q.league_status.ne("unknown").sum()),
                  not_in_eligible_pool=len(set(seen)-set(q.espn_id.dropna().astype(int))))


def ranks(z,with_league=False):
    out=[]
    # Fixed research candidate screen from FI-WAIVER-001. Rostered percentage
    # is global provider field, not individual league status.
    pools={
        "market_low_ownership":z[z.market_status.eq("matched")&z.percent_owned.le(MARKET_MAX)],
        "market_buy_low_watch":z[z.market_status.eq("matched")&z.percent_owned.ge(70)&z.quiet]}
    if with_league:
        pools["user_reported_free_agents"]=z[z.league_status.eq("free_agent")]
        pools["user_reported_waiver_claims"]=z[z.league_status.eq("on_waivers")]
    for pool,p in pools.items():
        for pos,g in p.groupby("position"):
            for method in MODELS:
                q=g.sort_values([method,"player_id"],ascending=[False,True]).head(3)
                for rank,r in enumerate(q.to_dict("records"),1):
                    out.append(dict(pool=pool,model=method,position=pos,rank=rank,
                        player_id=r["player_id"],espn_id=r["espn_id"],name=r["name"],team=r["team"],
                        percent_owned=r["percent_owned"],percent_change=r["percent_change"],
                        recent_points=r["recent_points"],opportunity=r["opportunity"],quiet=bool(r["quiet"]),
                        league_status=r.get("league_status","unknown")))
    return out


def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
    if isinstance(v,list):return [clean(x) for x in v]
    if isinstance(v,(float,np.floating)) and not np.isfinite(v):return None
    if isinstance(v,np.integer):return int(v)
    if isinstance(v,np.bool_):return bool(v)
    return v


def self_test():
    f=pd.DataFrame([dict(player_id="a",position="RB",team="DET",name="A",quiet=True,recent_points=4.,opportunity=8.),dict(player_id="b",position="RB",team="DET",name="B",quiet=True,recent_points=8.,opportunity=4.),dict(player_id="c",position="RB",team="DET",name="C",quiet=True,recent_points=3.,opportunity=12.)])
    master=pd.DataFrame({"gsis_id":["a","b","c"],"espn_id":[1,2,3]})
    payload=[{"id":1,"defaultPositionId":2,"proTeamId":8,"ownership":{"percentOwned":10.5}},{"id":2,"defaultPositionId":2,"proTeamId":8,"ownership":{"percentOwned":99}},{"id":3,"defaultPositionId":2,"proTeamId":8,"ownership":{"percentOwned":None}}]
    z,_=attach_market(f,master,payload)
    a=ranks(z);assert {x["player_id"] for x in a if x["pool"]=="market_low_ownership"}=={"a"}
    t=utc("2026-12-16T18:00:00Z")
    q,m=manual_intake(z,{"season":2026,"week":16,"observed_at_utc":t.isoformat(),"players":[{"espn_id":2,"status":"free_agent"},{"espn_id":3,"status":"on_waivers"}]},2026,16,t,t+pd.Timedelta(hours=1))
    a=ranks(q,True);assert {x["player_id"] for x in a if x["pool"]=="user_reported_free_agents"}=={"b"}
    assert {x["player_id"] for x in a if x["pool"]=="user_reported_waiver_claims"}=={"c"}
    assert all(x["league_status"]=="unknown" for x in a if x["player_id"]=="a")
    for offset in [-3,1]:
        try:manual_intake(z,{"season":2026,"week":16,"observed_at_utc":(t+pd.Timedelta(hours=offset)).isoformat(),"players":[{"espn_id":1,"status":"free_agent"}]},2026,16,t,t+pd.Timedelta(hours=2))
        except ValueError:pass
        else:raise AssertionError("Invalid timestamp accepted")
    print("MARKET_AND_LEAGUE_INTAKE_TESTS_PASS",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--season",type=int,required=True);parser.add_argument("--week",type=int,required=True)
    parser.add_argument("--end-week",type=int,required=True);parser.add_argument("--league-file",type=Path)
    args=parser.parse_args();self_test()
    raw=ROOT/"raw";raw.mkdir(parents=True,exist_ok=True)
    schedule,stats,master,snaps,receipts=read_sources(raw,args.season)
    before=now()
    cutoff=schedule_gate(schedule,args.season,args.week,args.end_week,before)
    # Prior week only, even if upstream contains future rows.
    p=w.player_rows(stats,args.season);p=p[p.week.lt(args.week)].copy()
    s,diag=w.snap_rows(snaps,master,args.season);s=s[s.week.lt(args.week)].copy()
    f=w.features(p,s,args.week)
    if f.empty:raise ValueError("No candidate features")
    payload,r=get_market(raw,args.season,args.week);receipts["espn_market_raw.json"]=r
    z,market=attach_market(f,master,payload)
    freeze=now()
    final_cutoff=schedule_gate(schedule,args.season,args.week,args.end_week,freeze)
    if cutoff!=final_cutoff or utc(r["received_at_utc"])>=cutoff:raise ValueError("Capture after cutoff")
    if market["valid_skill_percent_owned"]==0 or z.market_status.eq("matched").sum()==0:raise ValueError("No usable ownership data")
    league=None
    if args.league_file:
        z,league=manual_intake(z,json.loads(args.league_file.read_text()),args.season,args.week,freeze,cutoff)
    else:z["league_status"]="unknown"
    rows=ranks(z,with_league=bool(league))
    manifest=dict(experiment="FI-WAIVER-003",status="FROZEN_MARKET_ONLY" if league is None else "FROZEN_USER_REPORTED_LEAGUE",
         season=args.season,week=args.week,end_week=args.end_week,horizon_weeks=args.end_week-args.week+1,
         target="at least two documented starter-level PPR weeks in frozen calendar horizon",
         frozen_at_utc=freeze.isoformat(),pre_first_game_cutoff_utc=cutoff.isoformat(),source_receipts=receipts,
         candidates=len(z),matched_global_percent_owned=int(z.market_status.eq("matched").sum()),
         ownership_status_counts={str(k):int(v) for k,v in z.market_status.value_counts().items()},
         low_market_ownership_threshold=MARKET_MAX,matched_low_ownership=int((z.market_status.eq("matched")&z.percent_owned.le(MARKET_MAX)).sum()),
         matched_high_ownership_quiet=int((z.market_status.eq("matched")&z.percent_owned.ge(70)&z.quiet).sum()),
         market_diagnostics=market,snap_diagnostics=diag,league_intake=league,selection_counts=pd.Series([r["pool"] for r in rows]).value_counts().to_dict(),
         limitations=["Anonymous undocumented ESPN JSON endpoint; percentOwned is provider-reported and not verified against display or league roster.",
           "Observed at capture, not historical ownership or actual free-agency data. Unknown or unmatched never set to zero.",
           "Global <=30 and >=70 cutoffs are fixed exploratory thresholds, not user league roster availability.",
           "Former rank/spike/history screen reused; excludes players without two earlier recorded weeks. No future scoring or actuals stored.",
           "Two-week end-of-season horizon differs from original three-week research; grade separately, no cross-horizon comparisons.",
           "League intake, if provided, is user-reported and exact ESPN-ID matched; free agents/waivers separated; not listed=unknown.",
           "No add, claim, drop or trade submitted. No roster-cost recommendation without user roster."])
    candidates=clean(z.to_dict("records"))
    if any(any(k.startswith("actual") or k=="documented_breakout" for k in q) for q in candidates):raise ValueError("Outcome column in capture")
    result=clean(dict(manifest=manifest,candidates=candidates,rankings=rows))
    (ROOT/"frozen.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("WAIVER_FORWARD",json.dumps(result["manifest"],default=str,allow_nan=False),flush=True)

if __name__=="__main__":main()
