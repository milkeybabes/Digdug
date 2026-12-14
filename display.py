"""Presentation only: original 224x288 framebuffer remains unchanged."""
from pathlib import Path

NATIVE=(224,288)
BEZEL_SIZE=(1920,1080)
# Largest centred 7:9 rectangle entirely inside the supplied alpha opening.
APERTURE=(564,31,791,1017)


def layout(size, bezel=False):
    """Return optional artwork rect and game rect as x,y,w,h tuples."""
    w,h=size
    if not bezel:
        scale=min(w//224,h//288)
        if scale:
            gw,gh=224*scale,288*scale
        else:
            unit=min(w//7,h//9)
            gw,gh=7*unit,9*unit
        return None,((w-gw)//2,(h-gh)//2,gw,gh)
    unit=min(w//16,h//9)
    aw,ah=16*unit,9*unit
    ax,ay=(w-aw)//2,(h-ah)//2
    # Inward rounding keeps the entire game in the safe opening.
    x,y,rw,rh=APERTURE
    l=ax+(x*aw+1919)//1920;t=ay+(y*ah+1079)//1080
    r=ax+(x+rw)*aw//1920;b=ay+(y+rh)*ah//1080
    u=min((r-l)//7,(b-t)//9)
    gw,gh=7*u,9*u
    return (ax,ay,aw,ah),(l+(r-l-gw)//2,t+(b-t-gh)//2,gw,gh)


def window_size(scale,bezel,desktop):
    if not bezel:
        # Preserve integer scaling whenever the requested window fits.
        s=min(scale,desktop[0]//224,desktop[1]//288)
        return (224*s,288*s) if s else (min(224,desktop[0]),min(288,desktop[1]))
    u=min(288*scale//9,desktop[0]//16,desktop[1]//9)
    return 16*u,9*u


class Display:
    def __init__(self,pg,scale,bezel=False,full=False):
        self.pg=pg;self.scale=scale;self.bezel=bezel;self.full=full
        self.desktop=pg.display.get_desktop_sizes()[0]
        self.art=None;self.cache=None;self.cache_key=None
        self.set_mode()

    def set_mode(self):
        pg=self.pg
        # Leave room for title bar/taskbar in windowed mode.
        desktop=(self.desktop[0]-24,self.desktop[1]-96)
        self.win=pg.display.set_mode((0,0),pg.FULLSCREEN) if self.full else pg.display.set_mode(window_size(self.scale,self.bezel,desktop))
        self.cache_key=None
        pg.mouse.set_visible(False)

    def toggle_bezel(self):
        self.bezel=not self.bezel
        if not self.full:self.set_mode()

    def toggle_fullscreen(self):
        self.full=not self.full;self.set_mode()

    def draw(self,rgb):
        pg=self.pg;size=self.win.get_size();key=(size,self.bezel)
        if key!=self.cache_key:
            art_rect,self.game_rect=layout(size,self.bezel)
            self.cache=pg.Surface(size).convert();self.cache.fill((0,0,0))
            if art_rect:
                if self.art is None:
                    self.art=pg.image.load(str(Path(__file__).with_name('assets')/'bezel.png')).convert_alpha()
                self.cache.blit(pg.transform.smoothscale(self.art,art_rect[2:]),art_rect[:2])
            self.cache_key=key
        self.win.blit(self.cache,(0,0))
        x,y,w,h=self.game_rect
        if w and h:
            img=pg.image.frombytes(rgb,NATIVE,'RGB')
            self.win.blit(pg.transform.scale(img,(w,h)),(x,y))
        pg.display.flip()
