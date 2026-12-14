import unittest
import game_data as data
from pathlib import Path
from types import SimpleNamespace
from digdug import Scene,Assets,W,H
from cabinet import Cabinet,DemoInput
class CabinetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=Assets()
    def cabinet(self,**kw):
        o=dict(round=1,map=0,difficulty=1,invincible=False,lives=3,bonus_dip=24,direct=False,freeze_enemies=False);o.update(kw)
        return Cabinet(Scene,self.a,SimpleNamespace(**o))
    def test_credit_start(self):
        c=self.cabinet();self.assertFalse(c.start(1));c.coin();self.assertFalse(c.start(2));c.coin();self.assertTrue(c.start(2));self.assertEqual(c.credits,0);self.assertEqual(len(c.players),2);self.assertFalse(c.start(1))
    def test_title_demo_and_coin_interrupt(self):
        c=self.cabinet();self.assertEqual(len(c.render()),W*H*3)
        for _ in range(3000):
            c.update()
            if c.mode=='demo':break
        self.assertEqual(c.mode,'demo');self.assertEqual(c.scene.round,3);c.coin();self.assertEqual(c.mode,'title');self.assertEqual(c.credits,1);self.assertTrue(c.sound.active(0))
    def test_demo_commands(self):
        for index,expected in ((0,45),(1,37)):
            d=DemoInput(self.a,index)
            for _ in range(expected):self.assertEqual(d.step(),(None,False))
            self.assertIn(d.step()[0],(0,2,4,6))
    def test_handoff_independent_state(self):
        c=self.cabinet();c.coin();c.coin();c.start(2);a,b=c.players
        a.life.ready=0;a.control.score=1230;a.set_score(1230);a.v[200]=7;a.life.hit();a.life.hidden=True;a.life.timer=1
        c.update();self.assertEqual(c.active,1);self.assertEqual(a.life.spares,1);self.assertEqual(b.life.spares,2);self.assertEqual(b.control.score,0);self.assertNotEqual(b.v[200],7)
        b.life.ready=0;b.life.hit();b.life.hidden=True;b.life.timer=1;c.update();self.assertEqual(c.active,0);self.assertEqual(c.scene.control.score,1230);self.assertEqual(c.scene.v[200],7)
    def test_game_over_returns_title(self):
        c=self.cabinet(lives=1,allow_continue=False);c.coin();c.coin();c.start(1);c.scene.life.ready=0;c.scene.life.hit();c.scene.life.hidden=True;c.scene.life.timer=1
        c.update();self.assertTrue(c.scene.life.over)
        for _ in range(1000):
            c.update()
            if c.mode=='title':break
        self.assertEqual(c.mode,'title');self.assertEqual(c.credits,1)
    def test_score_render_no_vram_mutation(self):
        c=self.cabinet(direct=True);before=bytes(c.scene.v);c.render();self.assertEqual(bytes(c.scene.v),before)
    def test_score_blanks_match_hud_background(self):
        c=self.cabinet(direct=True)
        for score in (0,50,80,9990,100000,10):
            c.last[0]=score;c.high=max(10000,score)
            for age in (0,32):
                c.age=age;rgb=c.render();hud=rgb[:W*16*3]
                self.assertNotIn((0,0,0),[tuple(hud[i:i+3]) for i in range(0,len(hud),3)])
        c.title();c.last=[0,0];c.high=10000
        for mode in ('title','best'):
            c.mode=mode;rgb=c.render()
            self.assertEqual(rgb[(9*W+8)*3:(9*W+8)*3+3],b'\0\0\0')
    def test_two_player_score_blanks(self):
        c=self.cabinet();c.start(2,True);c.last=[80,1200]
        for active in (0,1):
            c.activate(active);c.age=32;rgb=c.render();hud=rgb[:W*16*3]
            self.assertNotIn((0,0,0),[tuple(hud[i:i+3]) for i in range(0,len(hud),3)])

    def test_demo_footer_matches_gameplay_lives(self):
        c=self.cabinet();c.begin_demo()
        self.assertEqual(c.scene.life.spares,2)
        before=bytes(c.scene.v)
        rgb=c.render()
        self.assertEqual(rgb[272*W*3:],c.scene.render()[272*W*3:])
        self.assertEqual(bytes(c.scene.v),before)
        for k in (0x1d,0x1b):
            for q in (k,k-1,k+31,k+32):self.assertEqual(before[q],0x7f)
        c.coin();self.assertEqual(c.mode,'title');self.assertEqual(c.credits,1)

    def test_demo_first_death_still_ends_demo(self):
        c=self.cabinet();c.begin_demo();c.scene.life.hit();c.scene.life.hidden=True;c.scene.life.timer=1
        c.update();self.assertEqual(c.mode,'best')

    def test_demo_internal_round_and_display_are_independent(self):
        c=self.cabinet(round=8,difficulty=0,map=3);c.begin_demo()
        s=c.scene
        self.assertEqual((s.round,s.difficulty,s.map),(3,2,0))
        self.assertEqual(s.v[0x23],0x11)
        self.assertFalse(s.show_flowers)
        self.assertEqual([(x-17,y+16) for x,y in s.rocks],[(32,64),(176,128),(48,176),(192,208)])
        self.assertEqual([(i,x-17,y+16) for i,x,y in s.enemies],[(0,112,96),(1,32,112),(2,80,192),(5,176,64),(6,144,224)])
        self.assertEqual(s.monsters.base,data.BASE_SPEEDS[34])
        c.demo_display_round=12;c.begin_demo();self.assertEqual((c.scene.v[0x24],c.scene.v[0x23]),(0x11,0x12))
        c.title();c.start(1,True);self.assertEqual(c.scene.round,8)

    def test_demo_downhill_speed_bonus(self):
        c=self.cabinet();c.begin_demo();s=c.scene
        m=s.monsters.actors[0];m.direction=4;m.acc=255
        speed=s.monsters.speeds[0];bonus=data.DOWNHILL_BONUS
        expected=(speed+bonus)&255
        if expected<40:expected=255
        s.monsters.walking_step(m)
        self.assertEqual(m.acc,255-expected)
        c.start(1,True);s=c.scene
        self.assertFalse(s.is_demo)
        m=s.monsters.actors[0];m.direction=4;m.acc=255
        s.monsters.walking_step(m)
        self.assertEqual(m.acc,255-s.monsters.speeds[0])

    def run_demo(self,index):
        c=self.cabinet();c.demo_index=index;c.begin_demo()
        for t in range(4000):
            c.update()
            if c.mode!='demo':break
        self.assertEqual(c.mode,'best');self.assertEqual(c.last,[0,0])
        self.assertFalse(c.scene.life.dying)
        return t+1

    def test_first_demo_duration(self):
        self.assertEqual(self.run_demo(0),2199)

    def test_second_demo_duration(self):
        self.assertEqual(self.run_demo(1),2143)

    def test_demo_player_stays_still_while_harpoon_extends(self):
        c=self.cabinet();c.begin_demo();s=c.scene
        origin=s.player;acc=s.control.acc
        s.tick(2,True,freeze=True,pump_pressed=True)
        self.assertTrue(s.pump.active)
        for _ in range(4):
            s.tick(2,True,freeze=True,pump_pressed=False)
            self.assertEqual(s.player,origin)
            self.assertEqual(s.control.acc,acc)
        self.assertEqual(s.pump.timer,0x32)
        s.pump.clear()
        s.tick(2,False,freeze=True,pump_pressed=False)
        self.assertNotEqual(s.player,origin)

    def test_demo_selector(self):
        for index,address in ((1,0x166d),(2,0x15e3)):
            c=self.cabinet(demo_sequence=index)
            self.assertEqual(c.mode,'demo');self.assertEqual(c.demo.ptr,0);self.assertIs(c.demo.script,data.DEMO_SCRIPTS[index-1])

    def test_demo_input_paused_during_death(self):
        c=self.cabinet();c.begin_demo();c.update();c.scene.life.hit()
        ptr,left=c.demo.ptr,c.demo.left
        for _ in range(159):c.update()
        self.assertEqual((c.demo.ptr,c.demo.left),(ptr,left))
        self.assertEqual(c.mode,'demo');c.update();self.assertEqual(c.mode,'best')
        self.assertEqual(c.scene.life.spares,2)

    def test_normal_downhill_from_round_four(self):
        for r in (3,4):
            s=Scene(self.a,round_no=r);m=s.monsters.actors[0];m.direction=4;m.acc=255
            speed=s.monsters.speeds[0]
            if r>=4:
                speed=(speed+data.DOWNHILL_BONUS)&255
                if speed<40:speed=255
            s.monsters.walking_step(m);self.assertEqual(m.acc,255-speed)
