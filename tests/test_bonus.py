import unittest
from pathlib import Path
from bonus import BonusLife, NORMAL, FIVE
from digdug import Assets, Scene

class BonusTests(unittest.TestCase):
    def test_all_dip_schedules(self):
        for lives,table in ((1,NORMAL),(2,NORMAL),(3,NORMAL),(5,FIVE)):
            for dip,(first,second,interval) in table.items():
                b=BonusLife(lives,dip)
                if not first:
                    self.assertFalse(b.check(800000));continue
                self.assertFalse(b.check(first-10));self.assertTrue(b.check(first));self.assertFalse(b.check(first))
                if second:
                    self.assertFalse(b.check(second-10));self.assertTrue(b.check(second));self.assertFalse(b.check(second))
                    if interval:self.assertTrue(b.check(second+interval))
                    else:self.assertFalse(b.check(800000))
                else:self.assertFalse(b.check(800000))
    def test_cutoff(self):
        b=BonusLife(3,32);self.assertFalse(b.check(900000));self.assertEqual(b.awards,0)
    def test_default_and_round_carry(self):
        s=Scene(Assets())
        s.control.score=20000;s.tick();self.assertEqual(s.life.spares,3)
        s.advance_round();s.life.ready=0;s.tick();self.assertEqual(s.life.spares,3)
        s.control.score=60000;s.tick();self.assertEqual(s.life.spares,4)
        s.control.score=120000;s.tick();self.assertEqual(s.life.spares,4)
    def test_respawn_carry(self):
        s=Scene(Assets(),lives=5)
        self.assertEqual(s.life.spares,4)
        s.control.score=20000;s.tick();self.assertEqual(s.life.spares,5)
        s.life.spares-=1;s.life.respawn();s.life.ready=0;s.tick();self.assertEqual(s.life.spares,4)
    def test_one_per_tick(self):
        b=BonusLife(3,32)
        self.assertTrue(b.check(120000));self.assertEqual(b.next,40000)
        self.assertTrue(b.check(120000));self.assertEqual(b.next,80000)
        self.assertTrue(b.check(120000));self.assertTrue(b.check(120000));self.assertFalse(b.check(120000))
