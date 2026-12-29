import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from player_scouting import load_scouting,profile_for_draft,player_depth,team_depth,DEFAULT
class ScoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.data=load_scouting()
    def test_full_draft_board(self):
        p=self.data["profiles"];m=p[p.adp_id.notna()]
        self.assertEqual(len(m),206);self.assertEqual(m.age.notna().sum(),206)
        self.assertEqual(m.depth_as_of.notna().sum(),205)
        self.assertEqual(m.adp_link_method.str.startswith("unique dated").sum(),6)
    def test_user_examples(self):
        p=self.data["profiles"]
        for name,age,team in [("Chuba Hubbard",26,"CAR"),("Chase Brown",25,"CIN")]:
            r=p[p.adp_name.eq(name)].iloc[0]
            actual=profile_for_draft(self.data,r.adp_id)
            self.assertEqual(actual.age,age);self.assertEqual(actual.team,team)
            self.assertEqual(player_depth(self.data,actual.profile_id).pos_rank.min(),1)
        r=p[p.adp_name.eq("Amari Cooper")].iloc[0]
        self.assertTrue(player_depth(self.data,r.profile_id).empty)
        r=p[p.adp_name.eq("Travis Hunter")].iloc[0]
        self.assertEqual(set(player_depth(self.data,r.profile_id).pos_abb),{"LCB","WR"})
    def test_chart_all_teams(self):
        p=self.data["profiles"];d=self.data["depth"]
        self.assertEqual(d.team.nunique(),32);self.assertEqual(len(p),2950)
        self.assertEqual(len(team_depth(self.data,"DET","WR")),11)
        self.assertEqual(p.age.isna().sum(),133)
        self.assertEqual(p.depth_status.eq("conflicting team entries").sum(),1)
    def test_opportunity_conservation(self):
        q=self.data["rooms"]
        self.assertTrue((q.prior_opp==q.departed+q.retained+q.unknown).all())
        self.assertEqual(q.departed.sum(),q.incoming_prior_opp.sum())
    def test_receipt(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/"manifest.json";f.write_bytes((DEFAULT/"manifest.json").read_bytes()+b"\n")
            with self.assertRaises(ValueError):load_scouting(f.parent)
if __name__=="__main__":unittest.main()
