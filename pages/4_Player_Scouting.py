"""Full historical roster scouting, not a current depth chart."""
import pandas as pd
import streamlit as st
from player_scouting import load_scouting,player_depth,team_depth,display_value as show

st.set_page_config(page_title="Player Scouting | The Corporation",layout="wide",page_icon="🏈")
st.title("The Corporation · Player Scouting")
st.warning("Historical preseason rehearsal: August 24, 2025 chart, before August 25 draft-price window. Preseason chart can include camp players who were later cut. Not a current depth chart or an injury report. No actual 2025 season scoring used.")
try:data=load_scouting()
except Exception as e:
    st.error(f"Cannot verify scouting archive: {e}");st.stop()
p,d,h,r,l=[data[k] for k in ["profiles","depth","history","rooms","ledger"]]
c1,c2,c3,c4=st.columns(4)
c1.metric("Player profiles",len(p));c2.metric("Draft board ages","206 / 206");c3.metric("NFL teams",d.team.nunique());c4.metric("Age not verified",int(p.age.isna().sum()))
a,b,c=st.tabs(["Player profile","Team depth charts","Opportunity context"])
with a:
    scope=st.radio("Players",["All","Archived ADP","Not in archived ADP"],horizontal=True)
    q=p if scope=="All" else p[p.adp_id.notna() if scope=="Archived ADP" else p.adp_id.isna()]
    find=st.text_input("Search name",placeholder="Chuba Hubbard, Chase Brown, Travis Hunter…")
    if find:q=q[q.player_name.str.contains(find,case=False,regex=False)|q.adp_name.fillna("").str.contains(find,case=False,regex=False)]
    labels={x.profile_id:f"{x.player_name} · {show(x.depth_teams)} · {show(x.depth_positions)}" for x in q.itertuples()}
    current=st.session_state.get("scout_profile")
    if not labels:st.info("No matching profile.")
    else:
        ids=list(labels)
        selected=st.selectbox("Player",ids,format_func=labels.get,index=ids.index(current) if current in ids else 0)
        x=q[q.profile_id.eq(selected)].iloc[0]
        st.subheader(x.player_name)
        c1,c2,c3,c4=st.columns(4)
        c1.metric("Age at cutoff",show(x.age))
        c2.metric("NFL seasons since rookie year",show(x.seasons_since_rookie))
        c3.metric("Dated chart team",show(x.team))
        c4.metric("Archived ADP",show(x.adp))
        st.caption(f"{x.depth_status} · as of {show(x.depth_as_of)}. ADP link: {show(x.adp_link_method)}. Missing ADP means absent from this archive, not universally undrafted.")
        st.dataframe(pd.DataFrame([{"Identity / bio":k,"Value":show(x[v])} for k,v in [("Date of birth","birth_date"),("Rookie season","rookie_season"),("Draft year","draft_year"),("NFL draft round","draft_round"),("NFL draft pick","draft_pick"),("Draft team","draft_team"),("College","college_name"),("Listed height (inches)","height"),("Listed weight (lb)","weight")]]),hide_index=True,use_container_width=True)
        st.caption("Biographical records from archived player master; height/weight values not independently time-qualified. Seasons since rookie year is elapsed calendar seasons, not verified accrued service time.")
        entries=player_depth(data,selected)
        if entries.empty:st.warning("No matched entry in this dated depth chart.")
        else:
            st.markdown("**Depth-chart assignments**")
            st.dataframe(entries[["team","pos_grp","pos_name","pos_slot","pos_rank","dt"]].rename(columns={"pos_grp":"Formation","pos_name":"Position","pos_slot":"Slot","pos_rank":"Provider rank","dt":"Snapshot"}),hide_index=True,use_container_width=True)
            if pd.notna(x.team):
                for pos in entries.pos_abb.unique():
                    peers=team_depth(data,x.team,pos)
                    st.markdown(f"**{x.team} {pos} depth chart**")
                    st.dataframe(peers[["pos_rank","pos_slot","player_name","age","adp"]].rename(columns={"pos_rank":"Provider rank","pos_slot":"Slot","player_name":"Player","age":"Age","adp":"ADP"}),hide_index=True,use_container_width=True)
        st.markdown("**Prior fantasy / workload history**")
        q=h[h.profile_id.eq(selected)]
        if q.empty:st.caption("No recorded scoring rows in the three prior fantasy seasons; unknown, not zero.")
        else:st.dataframe(q.drop(columns="profile_id").rename(columns={"season":"Season","ppr":"PPR W1–17","records":"Recorded weeks","ppg_recorded":"PPR / record","games30":"30+ records","games40":"40+ records"}).round(1),hide_index=True,use_container_width=True)
        st.caption("2022–24 only, Weeks 1–17. Recorded weeks are not verified active games. Defense and specialist scoring not modeled.")
with b:
    t=st.selectbox("NFL team",sorted(d.team.unique()),index=sorted(d.team.unique()).index("DET"))
    z=team_depth(data,t)
    positions=["All",*sorted(z.pos_abb.unique())]
    pos=st.selectbox("Depth position",positions)
    if pos!="All":z=z[z.pos_abb.eq(pos)]
    st.dataframe(z[["pos_grp","pos_abb","pos_slot","pos_rank","player_name","age","adp","team_conflict"]].rename(columns={"pos_grp":"Formation","pos_abb":"Pos","pos_slot":"Slot","pos_rank":"Provider rank","player_name":"Player","age":"Age","adp":"ADP","team_conflict":"Team conflict"}),hide_index=True,use_container_width=True)
    st.caption("Rank and slot are supplied by the depth-chart provider, not fantasy rankings. WR entries across different slots are shown; no invented overall role order. Conflicting team entries remain flagged.")
with c:
    st.caption("Compare prior W1–17 opportunities (attempts + carries + targets) by team and position with observed preseason chart membership. RB room includes FB. A player not found is unknown, not automatically departed. Incoming volume does not imply a new role or transfer of opportunities.")
    t=st.selectbox("Context team",sorted(r.team.unique()),index=sorted(r.team.unique()).index("DET"))
    po=st.selectbox("Context position",["QB","RB","WR","TE"],index=1)
    z=r[r.team.eq(t)&r.position.eq(po)].iloc[0]
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Prior room opportunities",f"{z.prior_opp:.0f}");c2.metric("Documented elsewhere",f"{z.departed:.0f}");c3.metric("Unknown membership",f"{z.unknown:.0f}");c4.metric("Incoming prior opportunities",f"{z.incoming_prior_opp:.0f}")
    q=l[l.prior_team.eq(t)&l.position.eq(po)].merge(p[["pid","player_name"]].dropna(subset="pid"),on="pid",how="left",validate="many_to_one")
    q["player_name"]=q.player_name.fillna(q.pid)
    st.dataframe(q[["player_name","prior_opp","snapshot_team","status"]].rename(columns={"player_name":"Player","prior_opp":"Prior opportunities","snapshot_team":"Chart team","status":"Membership evidence"}),hide_index=True,use_container_width=True)
    st.caption("This is an auditable opportunity ledger, not an improvement projection. Camp chart membership cannot guarantee roster membership or future usage.")
