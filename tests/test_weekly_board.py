import unittest
from weekly_board import load_board, annotated, alternatives
class WeeklyBoard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.b=load_board()
    def test_ownership(self):
        x=self.b.query("position=='QB' and projection==projection").sort_values("projection")
        a,b,c=x.pid.iloc[[0,-1,-2]]
        q=annotated(self.b,[a],[c],[b])
        self.assertTrue((q.ownership=="Unassigned").sum()==len(q)-3)
        out=alternatives(q,a)
        self.assertEqual(out.pid.tolist(),[b])
        self.assertGreater(out.projection_gap.iloc[0],0)
        self.assertEqual(q.loc[q.pid.eq(c),"ownership"].iloc[0],"Opponent")
        with self.assertRaises(ValueError):annotated(self.b,[a],[],[a])
        with self.assertRaises(ValueError):annotated(self.b,["unknown"])
    def test_unranked(self):
        q=annotated(self.b)
        self.assertTrue(q.loc[q.projection.isna(),"rank"].isna().all())
        self.assertTrue(q.loc[q.projection.notna(),"rank"].notna().all())
        for _,g in q[q.projection.notna()].groupby("position"):self.assertEqual(sorted(g["rank"]),list(range(1,len(g)+1)))
    def test_no_free(self):
        p=self.b.iloc[0].pid
        self.assertTrue(alternatives(annotated(self.b,[p]),p).empty)
if __name__=="__main__":unittest.main()
