import unittest
from pathlib import Path
from digdug import Assets,Scene
from enemy import Monster

class EnemyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=Assets()
    def test_original_speed_tables(self):
        s=Scene(self.a,difficulty=1)
        self.assertEqual(s.monsters.base,120)
        self.assertEqual(s.monsters.speeds,[128,133,176,137,146,187])
    def test_original_slots_and_scheduler(self):
        s=Scene(self.a);e=s.monsters
        self.assertEqual([m.slot for m in e.actors],[0,1,2,5])
        e.update();self.assertEqual([m.anim for m in e.actors],[1,1,1,0])
        e.update();self.assertEqual([m.anim for m in e.actors],[1,1,1,1])
    def test_walkability(self):
        s=Scene(self.a);e=s.monsters;m=Monster(0,0x71,0x80)
        s.v[:]=bytes([0x7f])*1024
        self.assertFalse(any(e.walkable(m,d) for d in (0,2,4,6)))
        s.v[:]=bytes([0x0c])*1024
        self.assertTrue(all(e.walkable(m,d) for d in (0,2,4,6)))
    def test_round_one_walk_ghost_and_reentry(self):
        s=Scene(self.a);e=s.monsters;seen=set();reentered=set();last={};before=bytes(s.v)
        starts=[(m.x,m.y) for m in e.actors]
        for _ in range(1200):
            e.update()
            for m in e.actors:
                if m.ghost:seen.add(m.slot)
                if last.get(m.slot,False) and not m.ghost:reentered.add(m.slot)
                last[m.slot]=m.ghost
                self.assertTrue(0<=m.x<=255 and 0<=m.y<=255)
        self.assertTrue(seen);self.assertTrue(reentered)
        self.assertNotEqual(starts,[(m.x,m.y) for m in e.actors])
        self.assertEqual(bytes(s.v),before)
if __name__=='__main__':unittest.main()
