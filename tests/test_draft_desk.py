import unittest
import numpy as np
from draft_desk import load_board,Desk,FORMATS,FIELDS

class DeskTests(unittest.TestCase):
    def setUp(self):
        self.board=load_board()
    def test_frozen_board(self):
        self.assertEqual(len(self.board),206)
        self.assertEqual(tuple(self.board.columns),FIELDS)
        self.assertFalse(any('actual' in c for c in self.board))
        self.assertAlmostEqual(float(self.board.loc[self.board.name.eq('Chase Brown'),'adp'].iloc[0]),20.1)
    def test_scenario(self):
        d=Desk(self.board,FORMATS[list(FORMATS)[0]],6)
        log=d.auto([],stop_round=2)
        self.assertEqual(len(log)+1,11)
        self.assertEqual(d.order[len(log)],d.seat)
        self.assertEqual(self.board.iloc[d.state(log)[0][d.seat]].name.tolist(),["Jahmyr Gibbs"])
        r=d.rankings(log,'market').set_index('name')
        self.assertTrue(r.loc['Chase Brown','window'])
        self.assertFalse(r.loc['Chuba Hubbard','window'])
        self.assertAlmostEqual(r.loc['Chase Brown','marginal'],50.277252,places=5)
        a=int(r.loc['Chase Brown','id']);b=int(r.loc['Chuba Hubbard','id'])
        x=d.two_pick_scenario(log,a,'market');y=d.two_pick_scenario(log,b,'market')
        self.assertEqual(x['next_pick'],y['next_pick']);self.assertNotEqual(x['next_id'],a)
        self.assertNotEqual(y['next_id'],b)
        self.assertEqual(len(log),10)
        nxt=d.add(log,a)
        self.assertNotIn(a,d.rankings(nxt,'market').id.tolist())
        with self.assertRaises(ValueError):d.add(nxt,a)
    def test_full_drafts(self):
        for fmt in FORMATS.values():
            for seat in (1,fmt['teams']):
                d=Desk(self.board,fmt,seat);log=[]
                while len(log)<len(d.order):
                    if d.order[len(log)]==d.seat:
                        r=d.rankings(log,'market');p=int(r[r.window].iloc[0].id)
                    else:p=d.ids[d.available(log)[0]]
                    log=d.add(log,p)
                teams,counts,_=d.state(log)
                self.assertEqual(len(set(log)),len(d.order))
                self.assertTrue(all(d.deficit(c)==0 for c in counts))
                self.assertTrue(all(len(t)==d.rounds for t in teams))

if __name__=='__main__':unittest.main()
