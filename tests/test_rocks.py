import unittest
from pathlib import Path
from digdug import Assets,Scene
from enemy import Monster
from player import footprint

class RockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=Assets()

    def fixture(self,invincible=True):
        s=Scene(self.a,invincible=invincible);r=s.rock_logic.actors[0];s.rock_logic.actors=[r];s.monsters.actors=[]
        s.v[:]=bytes([0x7f])*1024
        for y in range(r.y+16,r.y+64,8):
            a,b,c,d=footprint(r.x,y,0)
            for p in (a,b,c,d):s.v[p]=12
        return s,r

    def test_support_and_wobble(self):
        s,r=self.fixture();g=s.rock_logic
        a,b,c,d=footprint(r.x,r.y,0)
        s.v[c+1]=0x7f
        self.assertFalse(g.unsupported(r));g.update_rock(r);self.assertEqual(r.state,'rest')
        s.v[c+1]=12;g.update_rock(r);self.assertEqual((r.state,r.timer),('wobble',12))
        for _ in range(12):g.update_rock(r)
        self.assertEqual(r.y,64);g.update_rock(r);self.assertEqual((r.state,r.y),('fall',72))

    def test_crush_score_and_cleanup(self):
        for n,score in ((1,1000),(2,2500),(3,4000)):
            s,r=self.fixture();g=s.rock_logic
            s.monsters.actors=[Monster(i,r.x,r.y+24) for i in range(n)]
            for _ in range(100):g.update_rock(r)
            self.assertEqual(r.state,'gone');self.assertEqual(g.dropped,1)
            self.assertEqual(s.control.score,score);self.assertFalse(any(m.active for m in s.monsters.actors))
            for _ in range(20):g.update_rock(r)
            self.assertEqual(s.control.score,score);self.assertEqual(g.dropped,1)

    def test_player_crush_and_invincible(self):
        for inv in (False,True):
            s,r=self.fixture(inv);g=s.rock_logic;s.player=(r.x,r.y+24);s.control.x,s.control.y=s.player
            for _ in range(400):s.tick(freeze=True)
            self.assertEqual(r.state,'gone');self.assertEqual(s.life.spares,2 if inv else 1)
            if not inv:self.assertFalse(s.life.over)

    def test_original_round_one_natural_excavation(self):
        s=Scene(self.a,invincible=True);r=s.rock_logic.actors[0]
        for d,t,axis in ((6,81,0),(0,80,1),(2,113,0)):
            for _ in range(300):
                s.tick(d,freeze=True)
                if s.player[axis]==t:break
            self.assertEqual(s.player[axis],t)
        for _ in range(300):s.tick(freeze=True)
        self.assertEqual(r.state,'gone');self.assertNotIn((81,64),s.rocks)

if __name__=='__main__':unittest.main()
