"""Historical research draft page for NFL Edge. No live recommendations."""
import streamlit as st
import pandas as pd
import numpy as np
from player_scouting import load_scouting, profile_for_draft, player_depth, team_depth, display_value as scout_value
from draft_desk import Desk,FORMATS,FIELD_NAMES,DETAIL_FIELDS,load_board

st.set_page_config(page_title="Draft Desk | NFL Edge",layout="wide",page_icon="🏈")
st.title("NFL Edge · Draft Desk")
st.caption("Historical rehearsal · 2025 preseason archive · PPR · research-only")
st.info("Practice the decision process with our frozen 2025 research board. This is not a current or 2027 player ranking. No 2025 season outcomes enter these decisions, and the recommendations have not been independently validated.")
try:board=load_board()
except Exception as exc:
    st.error(f"Cannot verify the archived board: {exc}")
    st.stop()

st.caption("Open Player Scouting from the sidebar for the full historical player directory and team depth charts.")

fmt_name=st.selectbox("League format",list(FORMATS))
fmt=FORMATS[fmt_name]
seat=st.selectbox("Your draft slot",list(range(1,fmt["teams"]+1)),index=min(5,fmt["teams"]-1),key=f"seat_{fmt['teams']}")
field=st.selectbox("Decision forecast",list(FIELD_NAMES),format_func=FIELD_NAMES.get)
st.caption("Market is the existing scarcity research rule. Blend and ridge are experimental alternatives, not proven superior. Modeled roster includes one FLEX, two bench slots and maximum two QBs; only QB/RB/WR/TE.")
config=(fmt_name,seat)
if st.session_state.get("draft_config")!=config:
    st.session_state.draft_config=config;st.session_state.draft_log=[]
log=st.session_state.draft_log
desk=Desk(board,fmt,seat)
b1,b2,b3,b4=st.columns(4)
if b1.button("Reset draft"):st.session_state.draft_log=[];st.rerun()
if b2.button("Undo last pick",disabled=not log):st.session_state.draft_log=log[:-1];st.rerun()
if b3.button("Mock to my pick",disabled=len(log)==len(desk.order) or desk.order[len(log)]==desk.seat):
    st.session_state.draft_log=desk.auto(log);st.rerun()
if b4.button("Mock to round 2",disabled=bool(log)):
    st.session_state.draft_log=desk.auto([],stop_round=2);st.rerun()
teams,counts,free=desk.state(log)
k=len(log)
own_turn=k<len(desk.order) and desk.order[k]==desk.seat
my_roster=board.iloc[teams[desk.seat]][["name","position","adp",field]].rename(columns={"name":"Player","position":"Pos","adp":"ADP",field:"Season PPR projection"})
c1,c2,c3,c4=st.columns(4)
c1.metric("Overall pick",f"{k+1}" if k<len(desk.order) else "Complete")
c2.metric("Round",f"{k//desk.n+1}" if k<len(desk.order) else str(desk.rounds))
c3.metric("On the clock","You" if own_turn else f"Team {desk.order[k]+1}" if k<len(desk.order) else "Finished")
c4.metric("Your roster",f"{len(my_roster)}/{desk.rounds}")
with st.expander("Your roster & draft log",expanded=True):
    if not len(my_roster):st.caption("No selections yet.")
    else:st.dataframe(my_roster.round(1),hide_index=True,use_container_width=True)
    if log:
        selection=pd.DataFrame([dict(Pick=i+1,Owner="You" if desk.order[i]==desk.seat else f"Team {desk.order[i]+1}",Player=board.iloc[desk.index[p]]["name"],Position=board.iloc[desk.index[p]].position) for i,p in enumerate(log)])
        st.dataframe(selection.tail(12),hide_index=True,use_container_width=True)
        st.download_button("Export draft log",selection.to_csv(index=False),file_name="draft-log-2025.csv",mime="text/csv")
if k==len(desk.order):
    st.success("Practice draft complete. Reset to try another strategy.")
    st.stop()
legal=desk.available(log)
if not legal:
    st.error("No legal pick remains in this archive under the modeled roster rules. Undo or reset.")
    st.stop()
labels={int(board.iloc[i].player_id):f"{board.iloc[i]['name']} · {board.iloc[i].position} · ADP {board.iloc[i].adp:.1f}" for i in legal}
picked=st.selectbox("Record the actual next selection",list(labels),format_func=labels.get,key=f"record_{fmt_name}_{seat}_{k}")
if st.button("Record pick",type="primary"):
    st.session_state.draft_log=desk.add(log,picked);st.rerun()
if not own_turn:
    st.caption("Record preceding teams' selections or use the mock button. Advice is shown only when your team is on the clock.")
    st.stop()

st.header("Decision board")
position=st.radio("Target position",["All","QB","RB","WR","TE"],horizontal=True)
ranks=desk.rankings(log,field)
eligible=ranks if position=="All" else ranks[ranks.position.eq(position)]
window=eligible[eligible.window]
if not len(eligible):
    st.warning("No legal candidates at your selected position.")
    st.stop()
if len(window):
    best=window.iloc[0]
    st.success(f"Research pick: {best['name']} ({best.position}) · +{best.marginal:.1f} projected starter-value points")
    st.caption("Ranked by marginal projected season lineup value plus the existing 2% replacement-surplus tie preference, within the next two rounds of legally available mean-ADP candidates.")
else:
    st.warning("No candidates in the research policy's two-round ADP search window at this position. Compare outside-window players manually; no research pick asserted.")
show=eligible[["name","position","adp","projection","replacement","marginal","score","window"]].rename(columns={"name":"Player","position":"Pos","adp":"ADP","projection":"Season PPR","replacement":"Replacement","marginal":"Lineup gain","score":"Decision score","window":"Research window"})
st.dataframe(show.round(2),use_container_width=True,hide_index=True)
st.subheader("Compare two available players")
options=eligible.id.astype(int).tolist()
if len(options)<2:
    st.caption("Only one candidate remains in the selected position.")
    st.stop()
compare_labels={int(r.id):f"{r.name} · {r.position} · ADP {r.adp:.1f}" for r in eligible.itertuples()}
col1,col2=st.columns(2)
aid=col1.selectbox("Player A",options,format_func=compare_labels.get,key=f"compare_a_{k}_{position}_{field}",index=0)
other=[i for i in options if i!=aid]
bid=col2.selectbox("Player B",other,format_func=compare_labels.get,key=f"compare_b_{k}_{position}_{field}",index=0)
pa=board.iloc[desk.index[aid]];pb=board.iloc[desk.index[bid]]
ra=ranks[ranks.id.eq(aid)].iloc[0];rb=ranks[ranks.id.eq(bid)].iloc[0]
for col,p,r in [(col1,pa,ra),(col2,pb,rb)]:
    col.markdown(f"### {p['name']}")
    col.metric("Projected season PPR",f"{r.projection:.1f}")
    col.metric("Marginal roster gain",f"{r.marginal:+.1f}")
    col.caption(f"ADP {p.adp:.1f} · ADP dispersion {p.draft_std:.1f} picks")
    if r.adp_rank_gap>0:col.caption(f"At pick {k+1}, selection is {r.adp_rank_gap:.1f} picks earlier than mean ADP.")
    else:col.caption(f"At pick {k+1}, selection is {-r.adp_rank_gap:.1f} picks later than mean ADP.")
    if not r.window:col.warning("Outside the historical research search window.")
    scenario=desk.two_pick_scenario(log,int(p.player_id),field)
    if scenario:
        col.caption(f"Mean-ADP mock: next pick {scenario['next_pick']} · {scenario['next_name']} ({scenario['next_position']})")
        other_id=bid if int(p.player_id)==aid else aid
        other_name=board.iloc[desk.index[other_id]]["name"]
        status="still legally available" if other_id in scenario["available"] else "not legally available"
        col.caption(f"{other_name} is {status} at that next pick in this mock scenario.")
        col.metric("Projected lineup utility after next pick",f"{scenario['expected_lineup']:.1f}")
    if col.button(f"Draft {p['name']}",key=f"draft_{p.player_id}",type="secondary"):
        st.session_state.draft_log=desk.add(log,int(p.player_id));st.rerun()
if ra.score>rb.score+1e-9:preferred=pa["name"]
elif rb.score>ra.score+1e-9:preferred=pb["name"]
else:preferred=None
if preferred:
    st.write(f"On the selected forecast and current roster, **{preferred}** has the higher immediate decision score ({abs(ra.score-rb.score):.1f} utility-point gap).")
else:st.write("The two candidates are tied on the selected decision score.")
st.caption("The next-pick scenario assumes opponents choose legal players by mean ADP; it is not a probability or guarantee. It is shown for context and does not change the current recommendation.")
def detail(p,k):
    v=p[k]
    if pd.isna(v):return "Unknown"
    if k in ("peer_departed_share","peer_arrived_share"):return f"{float(v):.1%}" if bool(p.context_available) else "Unknown"
    return f"{float(v):.2f}"
detail_table=pd.DataFrame([{"Evidence":label,pa["name"]:detail(pa,key),pb["name"]:detail(pb,key)} for key,label in DETAIL_FIELDS.items()])
st.dataframe(detail_table,hide_index=True,use_container_width=True)
st.caption("Prior opportunities = pass attempts + rush attempts + targets per recorded game; recorded weeks are not verified games played. Role/context and ridge are challenger forecasts. Offensive line, current injury status and other unsupported factors are not silently scored.")
st.download_button("Export available decision board",show.to_csv(index=False),file_name="draft-board-2025.csv",mime="text/csv")

with st.expander("Detailed age, career and depth-chart profiles",expanded=True):
    try:
        scouting=load_scouting()
        for p in [pa,pb]:
            profile=profile_for_draft(scouting,int(p.player_id))
            st.markdown(f"**{p['name']}** · age {scout_value(profile.age)} · {scout_value(profile.team)} · rookie season {scout_value(profile.rookie_season)}")
            st.caption(f"NFL draft round {scout_value(profile.draft_round)}, pick {scout_value(profile.draft_pick)} · {profile.depth_status} · {scout_value(profile.depth_as_of)}")
            own=player_depth(scouting,profile.profile_id)
            if own.empty:st.caption("No dated chart entry; do not infer the role.")
            elif pd.notna(profile.team):
                peers=team_depth(scouting,profile.team,p.position)
                if not peers.empty:st.dataframe(peers[["pos_rank","pos_slot","player_name","age","adp"]].rename(columns={"pos_rank":"Depth rank","pos_slot":"Slot","player_name":"Player","age":"Age","adp":"ADP"}),hide_index=True,use_container_width=True)
            if st.button(f"Full scouting profile: {p['name']}",key=f"scout_{p.player_id}"):
                st.session_state["scout_profile"]=profile.profile_id
                st.switch_page("pages/4_Player_Scouting.py")
        st.caption("Age and dated chart are display-only; no change to recommendation scores. Snapshot 2025-08-24, not a current depth chart.")
    except Exception as e:
        st.error(f"Historical profile data unavailable: {e}")
