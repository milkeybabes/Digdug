import unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
from digdug import Assets,Scene,W,H
from cabinet import Cabinet
from highscore import Scores,name_text,table

class HighScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=Assets()
    def cabinet(self,path=None):
        return Cabinet(Scene,self.a,SimpleNamespace(round=1,map=0,difficulty=1,invincible=False,lives=1,bonus_dip=24,direct=False,freeze_enemies=False,scores_file=path))
    def test_factory_and_ties(self):
        s=Scores(self.a);self.assertEqual([name_text(r.initials) for r in s.rows],['N.N','A.A','M.M','C.C','O.O']);self.assertIsNone(s.rank(10000));self.assertEqual(s.insert(11000,2),0);self.assertEqual(s.insert(11000,3),1)
    def test_entry_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'scores.json';c=self.cabinet(p);c.start(1,True);c.scene.control.score=12340;c.scene.life.over=True
            for _ in range(1000):
                c.update()
                if c.mode=='initials':break
            self.assertEqual(c.mode,'initials');self.assertEqual(len(c.render()),W*H*3)
            for _ in range(3):c.update(2)
            c.update(None,True);c.update(None,False);c.update(None,True);c.update(None,False);c.update(None,True)
            self.assertEqual(c.mode,'score_result');self.assertEqual(name_text(c.scores.rows[0].initials),'A  ');self.assertEqual(len(c.render()),W*H*3)
            n=self.cabinet(p);self.assertEqual(n.high,12340);self.assertEqual(name_text(n.scores.rows[0].initials),'A  ')
    def test_two_players_both_rank(self):
        c=self.cabinet();c.start(2,True);c.scene.control.score=15000;c.scene.life.over=True
        for _ in range(1000):
            c.update()
            if c.mode=='initials':break
        for _ in range(3):c.update(None,False);c.update(None,True)
        c.age=254;c.update();self.assertEqual((c.mode,c.active),('game',1));c.scene.control.score=13000;c.scene.life.over=True
        for _ in range(1000):
            c.update()
            if c.mode=='initials':break
        self.assertEqual(c.entry_rank,1);self.assertEqual(c.scores.rows[1].score,13000)
    def test_table_addresses(self):
        s=Scores(self.a);v=bytearray([0x7f])*1024;table(v,s.rows,0)
        self.assertEqual(v[0x355],0x51);self.assertEqual(v[0x355-19*32],0x67);self.assertEqual(v[0x35d-19*32],0x28)
    def test_demo_never_saves(self):
        c=self.cabinet();c.begin_demo();c.scene.control.score=999999;c.demo.done=True;c.update();self.assertEqual(c.scores.rows[0].score,10000)
