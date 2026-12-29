"""Read-only historical scouting snapshot. Not an input to draft recommendations."""
from pathlib import Path
import base64, hashlib, io, json, zipfile
import pandas as pd

DEFAULT=Path(__file__).parent/"data/fi_player_scouting"
FILES={"profiles":"profiles-2025.csv","depth":"depth-2025.csv","history":"history-2022-24.csv","rooms":"team-opportunity-2025.csv","ledger":"opportunity-ledger-2025.csv"}
MANIFEST_SHA="9f1b019ef8965d48035bf160ea280f035f24d7cf06f1200ee7f3d776a16e3544"
def sha(v):return hashlib.sha256(v).hexdigest()
def load_scouting(path=DEFAULT):
    root=Path(path);raw=(root/"manifest.json").read_bytes()
    if sha(raw)!=MANIFEST_SHA:raise ValueError("Scouting manifest receipt mismatch")
    meta=json.loads(raw)
    parts=sorted(root.glob("bundle-part-*.b64"))
    if len(parts)!=8:raise ValueError("Scouting bundle part count mismatch")
    contents=base64.b64decode("".join(f.read_text().strip() for f in parts),validate=True)
    data={}
    with zipfile.ZipFile(io.BytesIO(contents)) as z:
        if set(z.namelist())!=set(FILES.values()):raise ValueError("Unexpected scouting archive entries")
        for key,name in FILES.items():
            v=z.read(name)
            if sha(v)!=meta["file_sha256"][name]:raise ValueError(f"Scouting data receipt mismatch: {name}")
            data[key]=pd.read_csv(io.BytesIO(v),dtype={"pid":str,"profile_id":str})
    p,d,h,r,l=[data[k] for k in FILES]
    if len(p)!=2950 or not p.profile_id.is_unique or d.team.nunique()!=32 or len(d)!=3214 or len(r)!=128:
        raise ValueError("Unexpected scouting coverage")
    if not set(d.profile_id)<=set(p.profile_id) or not set(h.profile_id)<=set(p.profile_id):raise ValueError("Unknown profile")
    m=p[p.adp_id.notna()]
    if len(m)!=206 or not m.adp_id.is_unique or m.age.notna().sum()!=206 or m.depth_as_of.notna().sum()!=205:raise ValueError("Draft profile mismatch")
    if not pd.to_datetime(d.dt,utc=True).lt(pd.Timestamp(meta["cutoff"])).all():raise ValueError("Depth after cutoff")
    if not h.season.isin([2022,2023,2024]).all():raise ValueError("Unexpected outcome season")
    return data

def profile_for_draft(data,adp_id):
    x=data["profiles"][data["profiles"].adp_id.eq(int(adp_id))]
    if len(x)!=1:raise ValueError("Unknown ADP profile")
    return x.iloc[0]
def player_depth(data,profile_id):
    return data["depth"][data["depth"].profile_id.eq(profile_id)].copy()
def team_depth(data,team,position=None):
    q=data["depth"][data["depth"].team.eq(team)].copy()
    if position is not None:
        q=q[q.pos_abb.eq(position)]
    return q.merge(data["profiles"][["profile_id","age","adp","adp_position","seasons_since_rookie"]],on="profile_id",validate="many_to_one").sort_values(["pos_grp","pos_abb","pos_rank","pos_slot","profile_id"])
def display_value(v):
    if pd.isna(v):return "Unknown"
    if isinstance(v,float) and v.is_integer():return str(int(v))
    return str(v)
