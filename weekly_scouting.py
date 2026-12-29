"""Pinned historical free-agent dossiers and same-position claim/drop evidence."""
from pathlib import Path
import base64, hashlib, io, json, zipfile
import pandas as pd
from weekly_board import load_board

ROOT=Path(__file__).parent/"data/fi_weekly_scouting"
ARCHIVE_SHA="57bae7d5f451a8d31702a2dfb620136ebf536c5a9d35a6f0ebac7082660b72cc"
FILES=("weekly-board-2025-w12.csv","profiles.csv","recent-history.csv","prior-room-usage.csv","depth-2025-w12.csv")
def sha(b):return hashlib.sha256(b).hexdigest()

def load_scouting(root=ROOT):
    manifest=json.loads((root/"manifest.json").read_text())
    expected=[f"archive-{i:02}.b64" for i in range(6)]
    if manifest["parts"]!=expected or manifest["archive_sha256"]!=ARCHIVE_SHA:raise ValueError("Archive manifest mismatch")
    content=base64.b64decode("".join((root/p).read_text() for p in expected),validate=True)
    if sha(content)!=ARCHIVE_SHA:raise ValueError("Archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        if set(z.namelist())!=set(FILES)|{"summary.json"}:raise ValueError("Unexpected archive files")
        s=json.loads(z.read("summary.json"))
        frames={}
        for name in FILES:
            data=z.read(name)
            if sha(data)!=s["file_sha256"][name]:raise ValueError("Scouting file digest mismatch")
            frames[name]=pd.read_csv(io.BytesIO(data),dtype={"pid":str,"key":str},low_memory=False)
    b,p,h,r,d=(frames[x] for x in FILES)
    for year,board in [(2024,load_board()),(2025,b)]:
        q=p[p.season.eq(year)]
        assert q.pid.is_unique and board.pid.is_unique and set(q.pid)==set(board.pid)
        assert len(q)==s["boards"][str(year)]["players"] and board.projection.notna().sum()==s["boards"][str(year)]["ranked"]
        assert set(q.week)=={12} and set(board.week)=={12} and set(board.season)=={year}
        assert q.age.notna().sum()==s["boards"][str(year)]["age"]
        assert q.chart_asof.notna().sum()==s["boards"][str(year)]["dated_depth"]
    assert len(d)==2294 and d.team.nunique()==32
    assert pd.to_datetime(d.dt,utc=True).lt(pd.Timestamp(s["cutoff25"])).all()
    assert h.record_week.lt(h.week).all()
    assert p[p.season.eq(2024)].chart_rank.isna().all()
    assert b.loc[b.pid.str.startswith("depth-espn:"),"projection"].isna().all()
    assert not any("actual" in c for c in b)
    return {"board2025":b,"profiles":p,"history":h,"room":r,"depth":d,"summary":s}

def comparison(board,profiles,owned_pid,free_pid):
    if owned_pid==free_pid:raise ValueError("Choose different players")
    q=board.set_index("pid")
    if owned_pid not in q.index or free_pid not in q.index:raise ValueError("Unknown player")
    a,b=q.loc[owned_pid],q.loc[free_pid]
    if a.ownership!="Your roster" or b.ownership!="Confirmed free":raise ValueError("Both ownership categories must be explicitly confirmed")
    if a.position!=b.position:raise ValueError("Compare the same position")
    p=profiles.set_index("pid")
    if not p.index.is_unique or owned_pid not in p.index or free_pid not in p.index:raise ValueError("Missing or ambiguous scouting profile")
    x,y=p.loc[owned_pid],p.loc[free_pid]
    if a.season!=x.season or b.season!=y.season or a.week!=x.week or b.week!=y.week:raise ValueError("Mismatched decision snapshot")
    deltas={k:float(b[k]-a[k]) if pd.notna(a[k]) and pd.notna(b[k]) else None for k in ["projection","p20","p90"]}
    verified=all(v.chart_status=="chart and prior team agree" and pd.notna(v.chart_rank) for v in [x,y])
    unresolved=any(i.startswith(("depth-espn:","unmapped-adp:")) for i in [owned_pid,free_pid])
    if unresolved or deltas["projection"] is None:verdict="Unresolved comparison — no defensible numeric upgrade"
    elif not verified:verdict="Verify team / depth / status before considering a claim"
    elif deltas["projection"]>0:verdict="Higher immediate baseline — investigate, not an automatic claim"
    else:verdict="No immediate baseline improvement — consider future role separately"
    return {"verdict":verdict,"deltas":deltas,"verified_chart_match":verified}

def team_context(data,profile):
    """Return dated chart when available, otherwise prior observed usage (not chart)."""
    if profile.season==2025 and pd.notna(profile.chart_team):
        d=data["depth"]
        return "Dated depth chart",d[d.team.eq(profile.chart_team)&d.pos_abb.eq(profile.position)][["player_name","pos_rank","pos_slot","dt","conflict"]].sort_values(["pos_rank","pos_slot"])
    r=data["room"]
    return "Prior two calendar weeks: recorded usage, NOT depth chart",r[r.season.eq(profile.season)&r.team.eq(profile.last_team)&r.position.eq(profile.position)][["player_display_name","recorded_opportunities","records"]]
