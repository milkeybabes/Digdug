import unittest
from display import layout,window_size,APERTURE

class DisplayTests(unittest.TestCase):
    def test_native_integer(self):
        self.assertEqual(layout((672,864)),(None,(0,0,672,864)))
        self.assertEqual(layout((1920,1080)),(None,(624,108,672,864)))
    def test_bezel_native(self):
        self.assertEqual(layout((1920,1080),True),((0,0,1920,1080),APERTURE))
    def test_bezel_aspect_and_bounds(self):
        for size in ((1280,720),(1366,768),(1920,1080),(2560,1440),(3440,1440),(1080,1920),(1536,864)):
            a,g=layout(size,True);x,y,w,h=g
            self.assertEqual(w*9,h*7)
            self.assertGreaterEqual(x,a[0]);self.assertGreaterEqual(y,a[1])
            self.assertLessEqual(x+w,a[0]+a[2]);self.assertLessEqual(y+h,a[1]+a[3])
            self.assertEqual(a[2]*9,a[3]*16)
    def test_window_sizes(self):
        self.assertEqual(window_size(3,False,(1920,1080)),(672,864))
        self.assertEqual(window_size(3,True,(1920,1080)),(1536,864))
        for mode in (True,False):
            w,h=window_size(6,mode,(1200,660));self.assertLessEqual(w,1200);self.assertLessEqual(h,660)
