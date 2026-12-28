"""Historical outcome audit separate from the Draft Desk forecast."""
import streamlit as st
import pandas as pd
from draft_audit import load_audit,audit_view

st.set_page_config(page_title="Draft Decision Audit | The Corporation",layout="wide",page_icon="🏈")
st.title("The Corporation · Draft Decision Audit")
st.warning("Historical post-season evaluation, 2020–2025. This page contains actual past outcomes; nothing on it is a draft recommendation or input to the Draft Desk. The experimental challenger did not establish an advantage.")
try:a=load_audit()
except Exception as e:
    st.error(f"Unable to verify research archive: {e}")
    st.stop()
st.caption("Same position, same 24-pick mean-ADP price band, at least two eligible candidates. The ADP policy picks the earliest-priced player; the challenger uses data from earlier seasons only. Not actual available players in a real draft room.")
c1,c2,c3=st.columns(3)
year=c1.selectbox("Season",["All",*range(2020,2026)])
pos=c2.selectbox("Position",["All","QB","RB","WR","TE"])
scope=c3.selectbox("Decisions",["All","Changed selections","Challenger event gains","Challenger event losses"])
q=audit_view(a,year,pos,scope)
if q.empty:st.info("No archived pair in this view.")
else:
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Decision slots",len(q))
    c2.metric("ADP value hits",int(q.draft_value_adp.sum()))
    c3.metric("Challenger value hits",int(q.draft_value_role.sum()))
    c4.metric("Challenger points difference",f"{q.points_delta.mean():+.1f}" if q.points_delta.notna().any() else "Unresolved")
    st.caption("Value hit: late positional ADP, starter-tier finish (RB/WR top 12, QB/TE top 6), and improvement of at least 6/3 positional ranks. Totals through Week 17. Points difference averages only resolved pairs. Unknown outcomes are retained as blank.")
    cols={"season":"Season","position":"Pos","price_range":"ADP band","name_adp":"ADP choice","adp_adp":"ADP price","finish_adp":"ADP finish","season_ppr_adp":"ADP PPR","name_role":"Challenger choice","adp_role":"Challenger price","finish_role":"Challenger finish","season_ppr_role":"Challenger PPR","points_delta":"Points difference"}
    st.dataframe(q[list(cols)].rename(columns=cols).round(1),hide_index=True,use_container_width=True)
st.divider()
st.subheader("Full study: repeated 30-point weeks")
st.caption("159 price-matched slots; 27 ADP hits, 15 role-model hits, 13 role-plus-prior-explosion hits. A hit requires two recorded 30-point games. This research does not justify a new Scare Factor draft ranking.")
st.caption("Historical evaluation reuses previously studied seasons. No real ownership or lineup utility is measured. An archived 2026 Hubbard case is not included, and players absent from the ADP provider's cohort cannot be identified by this test.")
