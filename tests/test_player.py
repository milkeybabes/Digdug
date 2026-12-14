"""Regression for CPU1 $14EF/$157B corner flag polarity, no pygame required."""
import unittest
from player import Player, footprint, DIRS

class Dummy:
    def __init__(self):
        self.v=bytearray([0x7f])*1024; self.player=(0x71,0x80); self.rocks=[]
    def set_score(self,n): pass

class CornerTests(unittest.TestCase):
    def test_back_flag_truth_table(self):
        for old in DIRS:
            for new in DIRS:
                if old==new: continue
                for tile in list(range(13))+[0x7e,0x7f,0x8c,0x8d,0x8e,0x8f]:
                    with self.subTest(old=old,new=new,tile=tile):
                        scene=Dummy(); p=Player(scene)
                        a,b,c,e=footprint(p.x,p.y,old)
                        pair={0:((c,5),(e,4)),2:((a,6),(c,7)),4:((a,1),(b,0)),6:((b,10),(e,11))}[new]
                        for addr,_ in pair:scene.v[addr]=tile
                        before=scene.v[:];p.back(old,new)
                        reverse=old==((new+4)&7)
                        # $157B returns bit zero set only for these inputs.
                        cap=tile==0x7f or (not reverse and tile in (0,1,4,5,6,7,10,11))
                        for addr,code in pair:before[addr]=code if cap else tile
                        self.assertEqual(scene.v,before)
                        self.assertEqual(p.dug,tile==0x7f)
    def test_open_tunnels_never_recapped(self):
        for old,new in [(0,2),(2,4),(4,6),(6,0),(0,4),(2,6)]:
            s=Dummy(); p=Player(s);s.v[:]=bytes([0x0c])*1024
            p.back(old,new);self.assertEqual(set(s.v),{0x0c})

    def test_reversal_caps_fresh_dirt_but_not_existing_tunnel(self):
        for old in DIRS:
            new=(old+4)&7
            s=Dummy();p=Player(s)
            a,b,c,e=footprint(p.x,p.y,old)
            pair={0:((c,5),(e,4)),2:((a,6),(c,7)),4:((a,1),(b,0)),6:((b,10),(e,11))}[new]
            p.back(old,new)
            self.assertEqual([s.v[k] for k,_ in pair],[v for _,v in pair])
            before=s.v[:];p.back(old,new);self.assertEqual(s.v,before)

    def test_demo_turn_preserves_fractional_clock(self):
        for demo,expected in ((False,0xb2),(True,0x90)):
            s=Dummy();s.is_demo=demo;p=Player(s);p.acc=0xe0
            p.update(0)
            self.assertEqual(p.direction,0);self.assertEqual(p.acc,expected)
            self.assertEqual(s.player,(0x71,0x80))

if __name__=='__main__':unittest.main()
