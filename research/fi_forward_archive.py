"""FI-LIVE-001: freeze genuinely forward projections and gate official exclusions.

No automated inactive extraction is claimed. The public page is observed and
hashed; if its schema is not validated, official events remain empty. A future
reviewed adapter may supply explicit game/player events with matching evidence.
"""
import hashlib
import json
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request,urlopen
import numpy as np
import pandas as pd
import pregame_availability_replay as old
import fi_pregame_replication as rep
import fi_participation_audit as pa

OFFICIAL_URL="https://www.nfl.com/inactives/"
MODEL="FI-0.6.6-frozen-role"
LEAD=pd.Timedelta(minutes=15)


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__();self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ("script","style") and self.skip:self.skip-=1
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)


def official_snapshot():
    started=datetime.now(timezone.utc)
    try:
        req=Request(OFFICIAL_URL,headers={"User-Agent":"NFL-Edge-FI research availability audit"})
        with urlopen(req,timeout=20) as r:
            body=r.read(4_000_001);final=r.geturl()
        received=datetime.now(timezone.utc)
        if urlparse(final).hostname not in ("www.nfl.com","nfl.com"):
            raise ValueError("Unexpected redirect host")
        if len(body)>4_000_000:raise ValueError("Page exceeds read limit")
        v=VisibleText();v.feed(body.decode("utf-8",errors="replace"))
        text=" ".join(v.parts).lower()
        status="PLACEHOLDER_NO_REPORT" if "check back soon" in text else "UNVERIFIED_PAGE_SCHEMA"
        return dict(url=OFFICIAL_URL,resolved_url=final,started_at=started.isoformat(),
                    received_at=received.isoformat(),sha256=hashlib.sha256(body).hexdigest(),
                    bytes=len(body),status=status,verified_events=0)
    except Exception as e:
        return dict(url=OFFICIAL_URL,started_at=started.isoformat(),
                    received_at=datetime.now(timezone.utc).isoformat(),status="FETCH_BLOCKED",
                    error=str(e),verified_events=0)


def parse_utc(value):
    try:
        t=pd.Timestamp(value)
        if t.tzinfo is None or pd.isna(t):return None
        return t.tz_convert("UTC")
    except (TypeError,ValueError):return None


def gate(player,events,sources,freeze):
    """Only explicit, independently reviewed game/player evidence can exclude.

    A missing or partial list never authorizes active. A SHA refers to the
    captured official evidence, not to a later page or asserted publication.
    """
    valid=[]
    deadline=min(freeze,parse_utc(player["kickoff_utc"])-LEAD)
    for e in events:
        if (e.get("game_id"),e.get("pid"))!=(player["game_id"],player["pid"]):continue
        if e.get("team")!=player["team"] or e.get("reviewed") is not True:continue
        if e.get("status") not in ("inactive","emergency_qb","active"):continue
        src=sources.get(e.get("sha256"))
        if not src or src.get("status")!="VERIFIED_REPORT":continue
        u=urlparse(src.get("url",""))
        if u.scheme!="https" or u.hostname not in ("nfl.com","www.nfl.com"):continue
        observed=parse_utc(e.get("observed_at"));captured=parse_utc(src.get("received_at"))
        if observed is None or captured is None or observed!=captured or observed>deadline:continue
        valid.append((observed,e["status"]))
    if not valid:return "unverified",False
    newest=max(t for t,_ in valid)
    states={v for t,v in valid if t==newest}
    if len(states)!=1:return "conflicting_official_events",False
    state=states.pop()
    return state,state=="inactive"


def upcoming(schedule,freeze):
    s=schedule[schedule.game_type.eq("REG")].copy()
    s["kickoff_utc"]=pd.to_datetime(s.gameday.astype(str)+" "+s.gametime.astype(str),
       format="%Y-%m-%d %H:%M",errors="coerce").dt.tz_localize("America/New_York",
       ambiguous="NaT",nonexistent="NaT").dt.tz_convert("UTC")
    s=s[s.kickoff_utc.gt(freeze+LEAD)&s.kickoff_utc.le(freeze+pd.Timedelta(days=8))&
        s.home_score.isna()&s.away_score.isna()]
    if s.game_id.duplicated().any():raise ValueError("Duplicate upcoming game")
    return s


def eligible_candidates(depth,players,schedule,injuries,freeze,official,sources):
    hist=players.sort_values(["player_id","week"])
    histories={pid:g for pid,g in hist.groupby("player_id")}
    if hist.duplicated(["week","player_id"]).any():raise ValueError("Duplicate weekly history")
    d=depth[depth.pos_abb.isin(old.FLOOR)].copy()
    d["pos_rank"]=pd.to_numeric(d.pos_rank,errors="coerce")
    d=d[d.snapshot_utc.lt(freeze)&d.snapshot_utc.ge(freeze-pd.Timedelta(days=7))]
    team_games=pd.concat([schedule[["season","week","game_id","kickoff_utc","home_team"]].rename(columns={"home_team":"team"}),
                         schedule[["season","week","game_id","kickoff_utc","away_team"]].rename(columns={"away_team":"team"})])
    if team_games.duplicated(["season","week","team"]).any():raise ValueError("Ambiguous team-game")
    rows=[];missing=[]
    for r in team_games.itertuples():
        a=d[d.team.eq(r.team)]
        if a.empty:missing.append(r.team);continue
        t=a.snapshot_utc.max();q=a[a.snapshot_utc.eq(t)]
        if set(q.pos_abb)!=set(old.FLOOR):missing.append(r.team);continue
        q=q[q.gsis_id.notna()&q.pos_rank.notna()&q.pos_rank.ge(1)]
        for (pid,pos),rank in q.groupby(["gsis_id","pos_abb"]).pos_rank.min().items():
            h=histories.get(pid)
            if h is None:continue
            h=h[h.week.lt(r.week)&h.season.eq(r.season)]
            if len(h)<3:continue
            b,v=old.project(h,pos)
            if b<old.FLOOR[pos]:continue
            rows.append(dict(season=int(r.season),week=int(r.week),game_id=r.game_id,
                kickoff_utc=r.kickoff_utc.isoformat(),pid=pid,team=r.team,position=pos,rank=int(rank),
                rank_group="rank1" if rank==1 else "rank2plus",depth_snapshot_utc=t.isoformat(),
                baseline=b,component=v,prior_games=len(h)))
    z=pd.DataFrame(rows)
    if z.empty:return z,missing,0
    ambiguous=z.duplicated(["season","week","pid"],False)
    n_ambiguous=int(ambiguous.sum());z=z[~ambiguous].copy()
    keys=["season","week","team","pid"]
    i=injuries[injuries.season_type.eq("REG")&injuries.gsis_id.notna()][
        ["season","week","team","gsis_id","report_status","practice_status"]].rename(columns={"gsis_id":"pid"}).drop_duplicates()
    conflicts=i.duplicated(keys,False)
    c=i[conflicts][keys].drop_duplicates().assign(report_status="conflicting",practice_status="conflicting")
    i=pd.concat([i[~conflicts],c],ignore_index=True)
    z=z.merge(i,on=keys,how="left",validate="one_to_one")
    z["report_status"]=z.report_status.fillna("unknown")
    z["practice_status"]=z.practice_status.fillna("unknown")
    for idx,r in z.iterrows():
        state,exclude=gate(r.to_dict(),official,sources,freeze)
        z.loc[idx,"official_status"]=state
        z.loc[idx,"hard_excluded"]=bool(exclude)
    return z,missing,n_ambiguous


def run(root=Path("fi_forward")):
    raw=root/"raw";raw.mkdir(parents=True,exist_ok=True)
    season=2026
    refs={}
    for name,relative in [
        ("schedule","schedules/games.csv"),("injuries",f"injuries/injuries_{season}.csv"),
        ("players",f"stats_player/stats_player_week_{season}.csv"),
        ("depth",f"depth_charts/depth_charts_{season}.csv")]:
        refs[name]=pa.retrieve_now(relative,raw/(name+".csv"))
    official=official_snapshot()
    freeze=pd.Timestamp(datetime.now(timezone.utc))
    schedule=pd.read_csv(raw/"schedule.csv",low_memory=False)
    s=upcoming(schedule[schedule.season.eq(season)],freeze)
    depth,diag=rep.strict_depth(pd.read_csv(raw/"depth.csv",low_memory=False))
    if depth is None:raise ValueError(f"Depth blocked: {diag}")
    p=pd.read_csv(raw/"players.csv",low_memory=False)
    p=p[p.season.eq(season)&p.season_type.eq("REG")&p.position.isin(old.FLOOR)&p.player_id.notna()]
    injuries=pd.read_csv(raw/"injuries.csv",low_memory=False)
    # No official events until a concrete source schema has been reviewed.
    z,missing,ambiguous=eligible_candidates(depth,p,s,injuries,freeze,[],{})
    if not z.empty:
        # Learn the frozen role estimator on completed, earlier weeks only.
        # Cut off every historical snapshot at its historical Tuesday cutoff.
        w=int(s.week.min())
        history_schedule=schedule[schedule.season.eq(season)&schedule.game_type.eq("REG")&
            schedule.week.lt(w)&schedule.week.le(14)]
        h,_=old.candidates(depth,history_schedule,p[p.week.lt(w)])
        if h.empty:raise ValueError("No earlier candidate training rows")
        for (pos,rank),g in z.groupby(["position","rank_group"]):
            prob=rep.role_probability(h,pos,rank)
            z.loc[g.index,"record_probability"]=prob
        z["frozen_projection"]=z.component*z.record_probability
        z["decision_projection"]=z.frozen_projection.where(~z.hard_excluded.astype(bool),0.)
        z["model"]=MODEL
        z["frozen_at_utc"]=freeze.isoformat()
        z=z.sort_values(["game_id","position","pid"])
        candidates=json.loads(z.to_json(orient="records",double_precision=12))
    else:candidates=[]
    manifest=dict(experiment="FI-LIVE-001",version="0.6.8",model=MODEL,
        frozen_at_utc=freeze.isoformat(),source_receipts=refs,official_source=official,
        upcoming_games=len(s),weeks=sorted(s.week.unique().tolist()),candidates=len(candidates),
        confirmed_official_exclusions=sum(bool(r["hard_excluded"]) for r in candidates),
        injury_flags=sum(r["report_status"]!="unknown" for r in candidates),
        missing_depth_teams=missing,ambiguous_candidate_rows=ambiguous,
        training_rows=len(h) if not z.empty else 0,
        limitations=["no official inactive extractor validated; no official events ingested",
            "injury status is advisory only, no inferred health from missing entries",
            "receipt time, not first publication; future schedule may change",
            "score-record proxy, not medically verified participation",
            "minimum three earlier recorded player games, fixed position floors",
            "not a live game-day refresh; frozen projection, no outcome yet",
            "research branch only; not a production recommendation"])
    archive=dict(manifest=manifest,candidates=candidates)
    path=root/"archive.json";path.write_text(json.dumps(archive,indent=2,allow_nan=False))
    print("FORWARD_SUMMARY",json.dumps(manifest,allow_nan=False),flush=True)
    print("FORWARD_ARCHIVE",json.dumps(archive,separators=(",",":"),allow_nan=False),flush=True)
    # Distinguish a genuine capture with no candidates from success.
    if not candidates:raise ValueError("No eligible future forecasts to freeze")


if __name__=="__main__":
    run()
