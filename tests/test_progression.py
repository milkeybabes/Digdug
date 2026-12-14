import unittest
from pathlib import Path
from digdug import Assets,Scene
from enemy import Monster

class ProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=Assets()
    def test_escape_and_exit(self):
        for slot in (0,5):
            s=Scene(self.a,invincible=True);m=Monster(slot,0x71,0x80,ghost=True);s.monsters.actors=[m]
            for i in range(5000):
                s.tick()
                if s.round==2:break
            self.assertEqual(s.round,2,(slot,m.x,m.y,m.ghost,s.progress.exit_open));self.assertEqual(s.life.spares,2)
    def test_exit_opens_after_delay(self):
        s=Scene(self.a,invincible=True);s.monsters.actors=s.monsters.actors[:1];s.progress.update();self.assertTrue(s.escape_mode)
        for _ in range(31):s.progress.update()
        self.assertFalse(s.progress.exit_open);s.progress.update();self.assertTrue(s.progress.exit_open)
        self.assertEqual(s.v[0x3a1],0x7e)
    def test_round_score_lives(self):
        s=Scene(self.a,invincible=True);s.control.score=1230;s.life.spares=1
        for m in s.monsters.actors:m.active=False
        s.tick();self.assertGreater(s.progress.clear_timer,0)
        for _ in range(s.progress.clear_timer):s.tick()
        self.assertEqual((s.round,s.control.score,s.life.spares,s.life.ready),(2,1230,1,120))
    def test_bonus_two_rocks(self):
        s=Scene(self.a,invincible=True);s.rock_logic.dropped=2;s.progress.update();self.assertTrue(s.progress.bonus_visible)
        s.progress.update();s.progress.update();self.assertEqual(s.control.score,400);self.assertFalse(s.progress.bonus_visible)
        for _ in range(100):s.progress.update()
        self.assertEqual(s.control.score,400)
    def test_bonus_timeout(self):
        s=Scene(self.a,invincible=True);s.player=(81,80);s.rock_logic.dropped=2;s.progress.update()
        for _ in range(600):s.progress.update()
        self.assertFalse(s.progress.bonus_visible);self.assertEqual(s.control.score,0)
