import unittest
from pathlib import Path
from digdug import Assets,Scene
from sound import SoundEngine,SAMPLES

class SoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.a=Assets()
    def engine(self):return SoundEngine()
    def test_all_original_tracks(self):
        for i in range(21):
            s=self.engine();s.request(i);duration=s.duration(i);audible=False
            for _ in range(duration):
                s.voices=[(0,0,0)]*3;s.play(i);audible|=any(v[2] for v in s.voices)
            self.assertTrue(audible,i);self.assertFalse(s.active(i),i)
    def test_pause_and_resume_walk(self):
        s=self.engine();s.frame(True);state=[v[:] for v in s.tracks[17]]
        self.assertEqual(s.frame(False),bytes(SAMPLES*4));self.assertEqual(s.tracks[17],state)
        s.frame(True);self.assertNotEqual(s.tracks[17],state)
    def test_pcm_and_priority(self):
        s=self.engine();s.request(8);pcm=s.frame(True)
        self.assertEqual(len(pcm),SAMPLES*4);self.assertTrue(any(pcm));self.assertNotIn(17,s.tracks)
        self.assertEqual(s.duration(8),289)
    def test_gameplay_requests(self):
        scene=Scene(self.a);scene.pump.launch();self.assertTrue(scene.sound.active(15))
        scene.life.hit();self.assertTrue(scene.sound.active(4));self.assertFalse(scene.sound.active(15))
    def test_silent_reset(self):
        s=self.engine();s.frame(True);s.stop_all();self.assertEqual(s.frame(False,False),bytes(SAMPLES*4))

class PlaybackTests(unittest.TestCase):
    def mixer(self,fmt=None,stereo_fails=False):
        from unittest.mock import Mock
        from types import SimpleNamespace
        pg=SimpleNamespace(error=RuntimeError,mixer=Mock())
        m=pg.mixer;m.get_init.side_effect=lambda: fmt_state[0]
        fmt_state=[fmt]
        def init(**kw):
            if stereo_fails and kw['channels']==2:raise RuntimeError('stereo unavailable')
            fmt_state[0]=(kw['frequency'],kw['size'],kw['channels'])
        m.init.side_effect=init;m.quit.side_effect=lambda:fmt_state.__setitem__(0,None)
        m.Channel.return_value.get_busy.return_value=False
        return pg
    def test_stereo_conversion_and_submit(self):
        from sound import PygameAudio,RATE
        from array import array
        pg=self.mixer((44100,-16,2));out=PygameAudio(pg)
        self.assertEqual(out.channels,2)
        self.assertEqual(pg.mixer.get_init(),(RATE,-16,2))
        pcm=array('h',[1200,-2000]).tobytes();out.sound(pcm)
        self.assertEqual(pg.mixer.Sound.call_args.kwargs['buffer'],array('h',[1200,1200,-2000,-2000]).tobytes())
        out.push(bytes(SAMPLES*8));pg.mixer.Channel.return_value.play.assert_called_once()
    def test_mono_fallback(self):
        from sound import PygameAudio
        pg=self.mixer(stereo_fails=True);out=PygameAudio(pg)
        self.assertEqual(out.channels,1);out.sound(b'\x01\x02')
        self.assertEqual(pg.mixer.Sound.call_args.kwargs['buffer'],b'\x01\x02')
    def test_device_failure_is_not_silent(self):
        from sound import PygameAudio
        pg=self.mixer();pg.mixer.init.side_effect=RuntimeError('no device')
        with self.assertRaisesRegex(RuntimeError,'no device'):PygameAudio(pg)
    def test_muted_does_not_open_mixer(self):
        from sound import PygameAudio
        pg=self.mixer();out=PygameAudio(pg,False);out.push(bytes(SAMPLES*8))
        pg.mixer.init.assert_not_called();pg.mixer.Sound.assert_not_called()
