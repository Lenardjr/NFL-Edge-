import unittest
from pathlib import Path
import pandas as pd
from weekly_board import annotated,load_board
from weekly_scouting import load_scouting,comparison,team_context

BROWN="00-0038597";HUBBARD="00-0036555"
class WeeklyScoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load_scouting();cls.b=cls.data["board2025"];cls.p=cls.data["profiles"].query("season==2025")
    def test_coverage(self):
        self.assertEqual(len(self.p),639)
        self.assertEqual(self.p.age.notna().sum(),633)
        self.assertEqual(self.p.chart_asof.notna().sum(),575)
        self.assertEqual(self.b.projection.notna().sum(),297)
        self.assertTrue(self.data["history"].record_week.lt(12).all())
        self.assertTrue(pd.to_datetime(self.data["depth"].dt,utc=True).lt(pd.Timestamp("2025-11-19T17:00Z")).all())
    def test_pair(self):
        q=annotated(self.b,[BROWN],free=[HUBBARD])
        r=comparison(q,self.p,BROWN,HUBBARD)
        self.assertTrue(r["verified_chart_match"]);self.assertAlmostEqual(r["deltas"]["projection"],-9.59676,places=5)
        self.assertIn("No immediate baseline improvement",r["verdict"])
        p=self.p.set_index("pid")
        self.assertEqual(p.loc[HUBBARD,"age"],26); self.assertEqual(p.loc[HUBBARD,"chart_rank"],2)
        title,room=team_context(self.data,p.loc[HUBBARD]);self.assertIn("Dated",title);self.assertIn("Rico Dowdle",room.player_name.tolist())
    def test_ownership(self):
        for q in [annotated(self.b,[BROWN]),annotated(self.b,opponent=[BROWN],free=[HUBBARD])]:
            with self.assertRaises(ValueError):comparison(q,self.p,BROWN,HUBBARD)
        q=annotated(self.b,[BROWN],free=[HUBBARD])
        with self.assertRaises(ValueError):comparison(q,self.p,BROWN,BROWN)
    def test_cross_position(self):
        qb=self.b.query("position=='QB'").pid.iloc[0]
        with self.assertRaises(ValueError):comparison(annotated(self.b,[BROWN],free=[qb]),self.p,BROWN,qb)
    def test_missing_projection(self):
        q=annotated(self.b,[BROWN],free=[HUBBARD]);q.loc[q.pid.eq(HUBBARD),"projection"]=float("nan")
        r=comparison(q,self.p,BROWN,HUBBARD);self.assertIsNone(r["deltas"]["projection"]);self.assertIn("Unresolved",r["verdict"])
    def test_chart_conflict(self):
        q=annotated(self.b,[BROWN],free=[HUBBARD])
        p=self.p.copy();p.loc[p.pid.eq(HUBBARD),"chart_status"]="chart vs prior team differs"
        r=comparison(q,p,BROWN,HUBBARD);self.assertFalse(r["verified_chart_match"]);self.assertIn("Verify",r["verdict"])
    def test_older_snapshot(self):
        p=self.data["profiles"].query("season==2024")
        b=load_board();rp=b[b.position.eq("RB")&b.projection.notna()].pid.tolist()[:2]
        r=comparison(annotated(b,[rp[0]],free=[rp[1]]),p,*rp)
        self.assertFalse(r["verified_chart_match"]);self.assertIn("Verify",r["verdict"])
        self.assertTrue(p.chart_asof.isna().all())
        title,_=team_context(self.data,p.iloc[0]);self.assertIn("NOT depth chart",title)
    def test_trend_missing(self):
        p=self.p
        self.assertTrue(p.loc[~(p.records_prior2.eq(2)&p.records_prev2.eq(2)),"opp_change"].isna().all())
    def test_wrong_year(self):
        q=annotated(self.b,[BROWN],free=[HUBBARD])
        with self.assertRaises(ValueError):comparison(q,self.data["profiles"].query("season==2024"),BROWN,HUBBARD)
if __name__=="__main__":unittest.main()
