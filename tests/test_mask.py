"""Original sprite $38/$06 must render opaque black over fresh dirt."""
import unittest
from pathlib import Path
from digdug import Assets, Scene, W

class MaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets=Assets()

    def test_mask_follows_player_without_modifying_tiles(self):
        s=Scene(self.assets); s.monsters.actors=[];s.rocks=[]
        # Fresh dirt, with no persistent tunnel in the test region.
        for p in range(0x40,0x3c0): s.v[p]=0x7f
        s.control.walking=False
        before=bytes(s.v)
        for x,y in [(0x71,0x80),(0x73,0x80),(0x75,0x80),(0x75,0x82)]:
            s.player=(x,y); rgb=s.render()
            # Row 1 of sprite $38 spans x=3..12. Player sprite $06 at
            # row 1 uses x=6..8, leaving x=3 and x=12 visibly black.
            for dx in (3,12):
                pos=((y+17)*W+x-17+dx)*3
                self.assertEqual(rgb[pos:pos+3],b'\0\0\0')
            pos=((y+17)*W+x-17+7)*3
            self.assertNotEqual(rgb[pos:pos+3],b'\0\0\0')
            self.assertEqual(bytes(s.v),before)

    def test_walking_disables_mask(self):
        s=Scene(self.assets); s.monsters.actors=[]; s.rocks=[]
        # Reproduce a transparent player pixel over a dirt-coloured tunnel edge.
        for p in range(0x40,0x3c0): s.v[p]=0x7f
        x,y=s.player
        pos=((y+17)*W+x-17+3)*3
        s.control.walking=True
        walking=s.render()
        s.life.hidden=True
        background=s.render()
        self.assertEqual(walking[pos:pos+3],background[pos:pos+3])
        self.assertNotEqual(walking[pos:pos+3],b'\0\0\0')
        s.life.hidden=False; s.control.walking=False
        self.assertEqual(s.render()[pos:pos+3],b'\0\0\0')

if __name__=='__main__': unittest.main()
