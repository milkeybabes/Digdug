import unittest
from pathlib import Path
from types import SimpleNamespace
from digdug import Assets,Scene
from cabinet import Cabinet

class EntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=Assets()
    def cabinet(self):
        return Cabinet(Scene,self.a,SimpleNamespace(round=1,map=0,difficulty=1,invincible=False,lives=3,bonus_dip=24,direct=True,freeze_enemies=False))
    def test_entry_music_and_ready(self):
        c=self.cabinet();s=c.scene
        self.assertEqual(s.player,(0xb1,8));self.assertEqual(s.v[0x20a],0x7f)
        actors=[(m.x,m.y) for m in s.monsters.actors]
        duration=(s.sound.duration(1)+1)//2
        for _ in range(200):c.update(6,True)
        self.assertEqual(s.player[0],0x71);self.assertGreater(s.player[1],8);self.assertLess(s.player[1],0x80)
        self.assertFalse(s.pump.active);self.assertEqual(s.control.score,0)
        for _ in range(duration-200):c.update(6,True)
        self.assertEqual(s.player,(0x71,0x80));self.assertEqual(s.control.direction,2)
        self.assertEqual(s.life.ready,120);self.assertFalse(s.sound.active(1));self.assertIsNone(s.life.entry)
        for _ in range(120):c.update(6,True)
        self.assertEqual(s.life.ready,0);self.assertEqual(s.player,(0x71,0x80));self.assertEqual(actors,[(m.x,m.y) for m in s.monsters.actors]);self.assertEqual(s.control.score,0)
        self.assertNotEqual(s.v[0x20a],0x7f)
    def test_all_round_entries(self):
        for r in range(1,256):
            s=Scene(self.a,r);s.life.start_entry()
            for _ in range(s.life.ready):s.life.tick()
            self.assertEqual(s.player,(0x71,0x80),r);self.assertEqual(s.control.direction,2,r);self.assertEqual(s.control.score,0,r)
    def test_second_player_first_entry_and_resume(self):
        c=self.cabinet();c.title();c.start(2,free=True);a,b=c.players
        for _ in range(a.life.ready):c.update()
        c.activate(1);self.assertEqual(b.player,(0xb1,8));self.assertIsNotNone(b.life.entry)
        for _ in range(b.life.ready):c.update()
        c.activate(0);self.assertEqual(a.player,(0x71,0x80));self.assertEqual(a.life.ready,120);self.assertIsNone(a.life.entry)
