import unittest
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256
from digdug import Assets,Scene
from cabinet import Cabinet

class ContinueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=Assets()
    def cabinet(self):
        c=Cabinet(Scene,self.a,SimpleNamespace(round=1,map=0,difficulty=1,invincible=False,lives=1,bonus_dip=24,direct=True,freeze_enemies=False))
        return c
    def finish(self):
        c=self.cabinet();s=c.scene;s.life.ready=0;s.life.hit();s.life.hidden=True;s.life.timer=1
        audible=False
        for _ in range(400):
            pcm=c.update();audible|=any(pcm)
            if c.mode=='continue':break
        self.assertTrue(audible);self.assertEqual(c.mode,'continue');self.assertFalse(c.sound.active(3));return c
    def test_gameover_tune_not_truncated(self):
        c=self.cabinet();c.scene.life.over=True
        c.update();self.assertTrue(c.sound.active(3))
        for _ in range(100):c.update();self.assertEqual(c.mode,'game')
        for _ in range(100):
            c.update()
            if c.mode=='continue':break
        self.assertEqual(c.mode,'continue');self.assertFalse(c.sound.active(3))
    def test_continue_at_same_round(self):
        c=self.finish();c.players[0].round=5;c.last[0]=2420
        self.assertFalse(c.start(1,pump=True));c.coin();self.assertEqual(c.mode,'continue')
        self.assertTrue(c.start(1,pump=True));self.assertEqual(c.scene.round,5);self.assertEqual(c.scene.control.score,0);self.assertEqual(c.credits,0)
    def test_start_without_pump_starts_new_game(self):
        c=self.finish();c.players[0].round=5;c.coin();self.assertTrue(c.start(1));self.assertEqual(c.scene.round,1)
    def test_timeout(self):
        c=self.finish();c.coin();c.age=1020;c.update();self.assertEqual(c.mode,'continue');c.update();self.assertEqual(c.mode,'title');self.assertEqual(c.credits,1)
    def test_reference_screen_hashes(self):
        c=self.cabinet();c.mode='continue';c.last=[2420,0];c.demo_display_round=2
        for credits,tick,expected in ((0,182,'910b074f0e1ab5a31286188cb2f5754a16666de4662a9d630110894ecbfe8ca4'),(1,752,'9917028a2075bcf3c1e1dbb3141258b72bb8aa1fb2306360cc73752f564eaa93')):
            c.credits=credits;c.age=tick
            self.assertEqual(sha256(c.render()).hexdigest(),expected)
