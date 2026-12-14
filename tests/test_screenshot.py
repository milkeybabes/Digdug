import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from digdug import screenshot, W, H

class ScreenshotTests(unittest.TestCase):
    def test_numbered_captures_preserve_existing_files(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); rgb=bytes(W*H*3)
            legacy=root/'digdug_round_001.png';legacy.write_bytes(b'legacy')
            first=screenshot(1,rgb,root)
            second=screenshot(1,bytes([255])*len(rgb),root)
            self.assertEqual(first.name,'digdug_round_001_0001.png')
            self.assertEqual(second.name,'digdug_round_001_0002.png')
            self.assertNotEqual(first.read_bytes(),second.read_bytes())
            self.assertEqual(legacy.read_bytes(),b'legacy')
            first.unlink()
            self.assertEqual(screenshot(1,rgb,root).name,'digdug_round_001_0003.png')
            self.assertEqual(screenshot(2,rgb,root).name,'digdug_round_002_0001.png')
