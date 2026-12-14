import unittest
from pathlib import Path
from types import SimpleNamespace
from digdug import Assets,Scene,W,H,address
from attract import Cast
from cabinet import Cabinet

class AttractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=Assets()
    def cabinet(self):
        return Cabinet(Scene,self.a,SimpleNamespace(round=1,map=0,difficulty=1,invincible=False,lives=3,bonus_dip=24,direct=False,freeze_enemies=False))
    def test_instruction_events(self):
        c=Cast(self.a);c.begin()
        for _ in range(0x72):c.tick()
        self.assertEqual(c.state,2);self.assertEqual(c.logo_y,16)
        for _ in range(0xa3):c.tick()
        self.assertEqual(len(c.fire),3);self.assertEqual(len(c.text),4)
        for _ in range(0xff-0xa3):c.tick()
        self.assertEqual(c.state,3)
        for _ in range(0xc2):c.tick()
        self.assertEqual(len(c.scores),5);self.assertEqual(c.actors[0][0],0)
        for _ in range(0x232-0xc2):c.tick()
        self.assertEqual(len(c.scores),5);self.assertEqual(c.actors[1][0],0)
        for _ in range(0x31a-0x232):c.tick()
        self.assertTrue(c.done)
    def test_complete_attract_cycle(self):
        c=self.cabinet();seen=[]
        for _ in range(10000):
            old=c.mode;c.update()
            if c.mode!=old:seen.append(c.mode)
            if len(seen)>=4:break
        self.assertEqual(seen,['demo','best','title','demo']);self.assertEqual(c.demo_index,2)
        self.assertEqual(c.credits,0);self.assertEqual(c.last,[0,0]);self.assertEqual(c.high,10000)
    def test_best_coin_interrupt(self):
        c=self.cabinet();c.mode='best';self.assertEqual(len(c.render()),W*H*3)
        c.coin();self.assertEqual(c.mode,'title');self.assertTrue(c.start(1))
    def test_coin_interrupts_instruction(self):
        c=self.cabinet();c.cast.begin();c.tdone=True;c.coin();self.assertEqual(c.credits,1);self.assertTrue(c.start(1))

    def test_title_surface_and_corner_overrides(self):
        c=self.cabinet()
        while c.tsteps<265:c.update()
        for k in (0x82,0xa2,0x83,0xa3,0x363,0x343,0x362,0x342):
            self.assertEqual(c.tv[k],0x8c)
        self.assertEqual(c.tv[0x8b],4)
        self.assertEqual(c.tv[0x36b],5)

    def test_transition_background_and_wipe(self):
        c=self.cabinet()
        while not c.tdone:c.update()
        def sample(rgb,x,y):
            p=(y*W+x)*3;return tuple(rgb[p:p+3])
        yellow=(222,222,0);blue=(0,0,174);black=(0,0,0)
        rgb=c.render()
        # Full-width sky, yellow outside the logo window, not stray old tiles.
        for x in (0,16,112,207,223):self.assertEqual(sample(rgb,x,24),blue)
        for x in (0,223):self.assertEqual(sample(rgb,x,128),yellow)
        while c.cast.state==1:c.update()
        for _ in range(31):c.update()
        self.assertEqual(c.cast.wipe,16)
        rgb=c.render();self.assertEqual(sample(rgb,0,128),yellow);self.assertEqual(sample(rgb,0,144),black)
        for _ in range(32):c.update()
        self.assertEqual(c.cast.wipe,32)
        rgb=c.render()
        for x in (0,16,112,207,223):self.assertEqual(sample(rgb,x,32),black)
        self.assertNotIn(blue,[tuple(rgb[p:p+3]) for p in range(16*W*3,48*W*3,3)])
