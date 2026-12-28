import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from weekly_board import load_board, annotated, alternatives
from waiver_hub import load_watchlist, free_watchlist, DEFAULT
class WaiverHubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b=load_board(); cls.w=load_watchlist(cls.b)
    def test_coverage_and_ownership(self):
        ids=self.w.pid.iloc[:4].tolist()
        self.assertTrue(free_watchlist(annotated(self.b),self.w).empty)
        q=annotated(self.b,[ids[0]],[ids[1]],[ids[2]],[ids[3]])
        self.assertEqual(free_watchlist(q,self.w).pid.tolist(),[ids[2]])
        self.assertTrue(free_watchlist(q,self.w,"QB").empty)
    def test_schedule_gap(self):
        p=self.w.query("games2==1").pid.iloc[0]
        x=free_watchlist(annotated(self.b,free=[p]),self.w).iloc[0]
        self.assertEqual(x.schedule_note,"Future schedule gap — monitor only")
        self.assertTrue(x.isna()["watch_rank"])
    def test_two_week_position_rank(self):
        p=self.w.query("games2==2 and position=='RB'").sort_values("watch_rank").pid.iloc[0]
        x=free_watchlist(annotated(self.b,free=[p]),self.w,"RB").iloc[0]
        self.assertEqual(x.watch_rank,1)
        self.assertEqual(x.position_pool,53)
    def test_wrong_board(self):
        with self.assertRaises(ValueError):load_watchlist(self.b.iloc[:1])
    def test_tampered_export(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"test.csv";p.write_bytes(DEFAULT.read_bytes()+b"\n")
            with self.assertRaises(ValueError):load_watchlist(self.b,p)
    def test_available_qb_remains_immediate_only(self):
        q=self.b.query("position=='QB' and projection==projection").sort_values("projection")
        own,free=q.pid.iloc[[0,-1]]
        b=annotated(self.b,own=[own],free=[free])
        self.assertEqual(alternatives(b,own).pid.tolist(),[free])
        self.assertTrue(free_watchlist(b,self.w).empty)
if __name__=="__main__":unittest.main()
