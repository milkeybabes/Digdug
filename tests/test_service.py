import unittest,tempfile,json
from pathlib import Path
from types import SimpleNamespace
from service import ServiceMenu, DEFAULTS, MAME_DEFAULTS, load_settings, save_settings, bonus_label
from digdug import Assets,Scene,W,H
from cabinet import Cabinet

class ServiceTests(unittest.TestCase):
    def test_persistence_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json'
            self.assertEqual(load_settings(p),DEFAULTS)
            p.write_text('{bad')
            self.assertEqual(load_settings(p),DEFAULTS)
            p.write_text(json.dumps({'lives':True,'difficulty':3,'bonus_dip':31,'allow_continue':0}))
            self.assertEqual(load_settings(p),dict(DEFAULTS,difficulty=3))
            v=dict(DEFAULTS,lives=5,allow_continue=False);save_settings(p,v)
            self.assertEqual(load_settings(p),v)
    def test_dynamic_bonus(self):
        self.assertEqual(bonus_label(3,24),'20K 60K ONLY')
        self.assertEqual(bonus_label(5,24),'20K ONLY')
        self.assertEqual(bonus_label(5,16),'30K 80K EVERY 80K')
        self.assertEqual(bonus_label(1,0),'NONE')
    def test_menu_apply_and_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            o=SimpleNamespace(**DEFAULTS,settings_file=Path(d)/'settings.json',round=1,map=0,invincible=False,freeze_enemies=False,direct=False)
            m=ServiceMenu(o);m.change(1);self.assertEqual(m.values['lives'],5);self.assertEqual(o.lives,3)
            m.move(-1);self.assertEqual(m.confirm(),'cancel');self.assertFalse(o.settings_file.exists())
            m.selected=4;m.confirm();self.assertEqual(m.values,MAME_DEFAULTS)
            m.selected=0;m.change(1);m.selected=5;self.assertEqual(m.confirm(),'apply');m.apply(o)
            self.assertEqual(load_settings(o.settings_file)['lives'],5)
            c=Cabinet(Scene,Assets(),o);c.start(1,free=True)
            self.assertEqual(c.scene.life.spares,4);self.assertEqual(c.scene.difficulty,0)
    def test_frame(self):
        m=ServiceMenu(SimpleNamespace(**DEFAULTS));a=Assets();rgb=m.render(a)
        self.assertEqual(len(rgb),W*H*3);self.assertGreater(len(set(rgb)),4)
        m.move(1);self.assertNotEqual(rgb,m.render(a))
