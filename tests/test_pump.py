import unittest
from pathlib import Path
from digdug import Assets,Scene
from enemy import Monster
from player import DIRS

class PumpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=Assets()
    def fixture(self,d=2,slot=0,y=0x80):
        s=Scene(self.a);s.control.x=0x71;s.control.y=y;s.player=(0x71,y)
        s.control.direction=d;dx,dy=DIRS[d]
        m=Monster(slot,0x71+32*dx,y+32*dy);s.monsters.actors=[m]
        s.v[:]=bytes([0x0c])*1024
        return s,m
    def tick(self,s,held=True,d=None):
        if s.pump.update(held,d) and not s.pump.active:s.control.update(d)
        s.monsters.update(freeze=True)
    def hook(self,s,m):
        for _ in range(30):
            self.tick(s)
            if s.pump.target is m:break
        self.assertIs(s.pump.target,m);self.assertEqual(m.inflation,1)
    def test_four_directions(self):
        for d in DIRS:
            s,m=self.fixture(d);self.hook(s,m)
            self.assertEqual(s.pump.direction,d)
    def test_pop_score_and_no_repeat(self):
        for slot,score in ((0,300),(5,600)):
            s,m=self.fixture(slot=slot);self.hook(s,m);stages={1};start=s.player
            for _ in range(200):
                self.tick(s,True,2);stages.add(m.inflation)
                if s.pump.target is m: self.assertEqual(s.player,start)
                if not m.active:break
            self.assertFalse(m.active);self.assertTrue({1,2,3,4}.issubset(stages));self.assertEqual(s.control.score,score)
            for _ in range(60):self.tick(s)
            self.assertFalse(s.pump.active);self.assertEqual(s.control.score,score)
    def test_release_stationary_deflates(self):
        s,m=self.fixture();self.hook(s,m)
        for _ in range(150):self.tick(s,False)
        self.assertTrue(m.active);self.assertEqual(m.inflation,0);self.assertIsNone(s.pump.target);self.assertEqual(s.control.score,0)
    def test_release_move_detaches(self):
        s,m=self.fixture();self.hook(s,m);start=s.player
        for _ in range(12):self.tick(s,False,6)
        self.assertIsNone(s.pump.target);self.assertNotEqual(s.player,start);self.assertTrue(m.active)
    def test_dirt_blocks_and_hold_no_refire(self):
        s,m=self.fixture();s.v[:]=bytes([0x7f])*1024
        for _ in range(60):self.tick(s)
        self.assertIsNone(s.pump.target);self.assertFalse(s.pump.active);self.assertEqual(m.inflation,0)
        self.tick(s,False);self.tick(s,True);self.assertTrue(s.pump.active)
    def test_original_cable_data(self):
        s,m=self.fixture();self.tick(s)
        self.assertEqual([x[:2] for x in s.pump.sprites()],[(0x37,8),(0x37,8),(0x36,8)])
        self.assertEqual(s.pump.deflate_time(),0x24)
    def test_demo_held_and_launch_are_independent(self):
        s,m=self.fixture()
        s.pump.update(True,None,pressed=False)
        self.assertFalse(s.pump.active)
        s.pump.update(True,None,pressed=True)
        self.assertTrue(s.pump.active)
        self.assertTrue(s.pump.held)

    def test_demo_harpoon_initial_dwell(self):
        s,m=self.fixture();s.is_demo=True;s.pump.update(True,None,pressed=True)
        self.assertEqual(s.pump.timer,0x36);origin=list(s.pump.segments)
        for timer in (0x35,0x34,0x33,0x32):
            s.pump.update(True,None,pressed=False)
            self.assertEqual(s.pump.timer,timer);self.assertEqual(s.pump.segments,origin)
        s.pump.update(True,None,pressed=False)
        self.assertEqual(s.pump.timer,0x30);self.assertNotEqual(s.pump.segments,origin)
        s,m=self.fixture();s.pump.update(True,None,pressed=True)
        self.assertEqual(s.pump.timer,0x32)

    def test_normal_scene_harpoon_blocks_movement_until_clear(self):
        for direction in DIRS:
            with self.subTest(direction=direction):
                s,m=self.fixture();s.monsters.actors=[];s.rocks=[]
                s.rock_logic.actors=[]
                origin=s.player;acc=s.control.acc;steps=s.control.steps
                s.tick(direction,True,freeze=True)
                self.assertTrue(s.pump.active)
                self.assertEqual(s.pump.direction,2)
                self.assertEqual(s.player,origin)
                for i in range(60):
                    if not s.pump.active:break
                    self.assertEqual(s.player,origin)
                    self.assertEqual(s.control.acc,acc)
                    self.assertEqual(s.control.steps,steps)
                    self.assertEqual(s.control.direction,2)
                    s.tick(direction,False,freeze=True)
                self.assertFalse(s.pump.active)
                self.assertGreater(i,1)
                for _ in range(8):s.tick(direction,False,freeze=True)
                self.assertNotEqual(s.player,origin)

if __name__=='__main__':unittest.main()
