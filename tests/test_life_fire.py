import unittest
from pathlib import Path
from digdug import Assets,Scene
from enemy import Monster

class FireLifeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=Assets()

    def test_fire_clearance_and_sprites(self):
        s=Scene(self.a,invincible=True);e=s.monsters
        for d in (2,6):
            m=Monster(5,0x71,0x80,direction=d)
            s.v[:]=bytes([0x7f])*1024;self.assertEqual(e.fire_clearance(m),3)
            s.v[:]=bytes([0x0c])*1024;self.assertEqual(e.fire_clearance(m),0)
            for clearance in (0,1,2):
                m.fire_timer=14;m.fire_clearance=clearance;m.flames=0;maxlen=0
                while m.fire_timer:
                    e.fire_step(m);maxlen=max(maxlen,m.flames)
                    if m.flames:
                        sprites=e.fire_sprites(m);self.assertEqual(len(sprites),m.flames)
                        self.assertEqual(sprites[-1][2],m.x+16*m.flames*(1 if d==2 else -1))
                self.assertEqual(maxlen,3-clearance);self.assertEqual(m.flames,0)

    def test_flame_hit(self):
        s=Scene(self.a);m=Monster(5,0x61,0x80,direction=2)
        m.fire_timer=5;m.fire_clearance=0
        s.monsters.fire_step(m);self.assertTrue(s.life.dying)
        self.assertEqual(s.player_sprite,0x4d)

    def test_contact_and_inflation_protection(self):
        s=Scene(self.a);m=s.monsters.actors[0];m.x,m.y=s.player;m.inflation=1
        self.assertFalse(s.life.collision());m.inflation=0;m.ghost=True
        self.assertTrue(s.life.collision());self.assertFalse(m.ghost)
        self.assertEqual(s.life.timer,0xa0)
        self.assertFalse(s.life.hit())

    def test_death_and_respawn(self):
        s=Scene(self.a);s.control.score=1230;s.set_score(1230)
        s.monsters.actors[0].active=False;s.v[0x180]=12
        self.assertTrue(s.life.hit());oldpos=s.player
        for _ in range(60):s.tick(2)
        self.assertEqual(s.player,oldpos);self.assertFalse(any(m.visible for m in s.monsters.actors))
        for _ in range(20):s.tick(2)
        self.assertEqual(s.player_sprite,0x18)
        for _ in range(80):s.tick(2)
        self.assertTrue(s.life.hidden)
        for _ in range(60):s.tick(2)
        self.assertEqual(s.life.spares,1);self.assertEqual(s.life.ready,120)
        self.assertEqual(s.control.score,1230);self.assertEqual(s.v[0x180],12)
        self.assertNotIn(0,[m.slot for m in s.monsters.actors]);self.assertFalse(s.life.hidden)
        self.assertEqual(len(s.life.words()),7)

    def test_game_over_and_invincibility(self):
        s=Scene(self.a,invincible=True);self.assertFalse(s.life.hit());self.assertFalse(s.life.dying)
        s=Scene(self.a);s.life.spares=0;s.life.hit()
        for _ in range(220):s.tick()
        self.assertTrue(s.life.over);self.assertEqual(len(s.life.words()),4)
        self.assertEqual(len(s.render()),224*288*3)

if __name__=='__main__':unittest.main()
