"""CPU0 Rev 2 rock logic ($1F00, $1F75–$2329, $290C).
Native state machine; ROM tables and MIT digdug-decomp reference.
"""
from dataclasses import dataclass, field
import game_data as data
from player import footprint

LEFT={9,8,12,3,1,5,6,7}
RIGHT={9,8,12,2,0,4,10,11}
CAP={0:2,1:3,5:3,6:3,7:3,4:2,10:2,11:2,8:12,9:12}
SCHEDULE=((1,),(6,),(4,5),(2,3))

@dataclass
class Rock:
    slot:int
    x:int
    y:int
    state:str='rest'
    timer:int=0
    code:int=0x1e
    victims:list=field(default_factory=list)
    hit_player:bool=False
    score_sprite:tuple|None=None
    struck:bool=False

class Rocks:
    def __init__(self,scene,raw):
        self.scene=scene
        self.actors=[Rock(i,((b<<4)&255)+1,b&240) for i,b in enumerate(raw) if b]
        self.frame=0;self.dropped=0;self.crushed_player=None

    def read(self,p):return self.scene.v[p] if 0<=p<1024 else 0x7f
    def cap(self,p):
        if self.read(p-1)!=0x7f and self.read(p) in CAP:self.scene.v[p]=CAP[self.read(p)]

    def unsupported(self,r):
        if r.y>=0xf0:return False
        _,_,a,b=footprint(r.x,r.y,0)
        if self.read(a+1)!=0x7f and self.read(b+1)!=0x7f:
            self.cap(a);self.cap(b)
        return self.read(a+1) in LEFT and self.read(b+1) in RIGHT

    def sync(self):
        self.scene.rocks=[(r.x,r.y) for r in self.actors if r.state!='gone' and r.x]

    def impact(self,r):
        r.state='shatter';self.scene.sound_event(12);r.timer=0x14
        if r.struck and not r.hit_player:r.y-=8

    def fall(self,r):
        s=self.scene;px,py=s.player
        if self.crushed_player is r:
            s.player=(px,min(0xee,py+8));s.control.x,s.control.y=s.player
        elif self.crushed_player is None and not s.life.invincible and not s.life.dying and abs(px-r.x)<7 and ((py-r.y)&255)<18:
            if s.life.hit():
                r.hit_player=True;r.struck=True;self.crushed_player=r
                s.player=(px,py-2);s.control.x,s.control.y=s.player
                s.player_flip=0;s.player_sprite=0x1d if s.control.direction&2 else 0x1c
        for m in s.monsters.actors:
            if not m.active or m.inflation==4:continue
            if m.crushed:
                if m in r.victims:m.y=(m.y+8)&255
                continue
            mx,my=m.x,m.y
            if m.inflation>=2:
                mx-=8;my-=4 if m.inflation==2 else 8
                hit=(-24<mx-r.x<9 and ((my-r.y)&255)<12)
            else:hit=abs(mx-r.x)<12 and ((my-r.y)&255)<12
            if hit:
                if s.pump.target is m:s.pump.clear()
                if m.inflation>=2:m.x=mx+8;m.y=r.y+8
                m.y=(m.y-2)&255;m.crushed=True;m.inflation=0;m.ghost=False;m.flames=0;m.fire_timer=0
                m.code=0x26 if m.fygar else 0x22;m.color=2 if m.fygar else 1
                r.victims.append(m);r.struck=True;s.sound_event(10,True)
        r.y+=8

    def update_rock(self,r):
        if r.state=='gone':return
        if r.state=='shatter':
            t=r.timer
            if t==0:
                r.state='gone';r.score_sprite=None;self.dropped+=1
                if self.crushed_player is r:
                    self.crushed_player=None;self.scene.life.timer=0xc8;self.scene.life.rock_death=True
                return
            r.timer-=1
            if t==4:
                n=len(r.victims)
                for m in r.victims:m.active=False;m.visible=False
                if n:
                    s=self.scene
                    pts=data.ROCK_POINTS[n]
                    s.control.score+=pts;s.set_score(s.control.score)
                    r.score_sprite=(0x3e+n,r.x-8,r.y);r.x=0
            elif not r.victims:
                r.code={0x12:0x74,9:0x75,5:0x32}.get(t,r.code)
            return
        open_=self.unsupported(r)
        if not open_:
            if r.state!='rest':self.impact(r)
            return
        if r.state=='rest':r.state='wobble';r.timer=12;return
        if r.state=='wobble':
            t=r.timer
            if t in (12,6):r.code=0x1f
            elif t in (9,3):r.code=0x1e
            elif t<10:
                for m in self.scene.monsters.actors:
                    if m.direction==0:m.direction=4
            if t:r.timer-=1;return
            r.state='fall';self.scene.sound_event(13)
        self.fall(r)

    def update(self):
        phase=self.frame&3;self.frame+=1
        for r in self.actors:
            if r.slot in SCHEDULE[phase]:self.update_rock(r)
        self.sync()

    def sprites(self):
        for r in self.actors:
            if r.state!='gone' and r.x:yield r.code,4,r.x,r.y,0
            if r.score_sprite:
                c,x,y=r.score_sprite;yield c,10,x,y,0;yield 0x47,10,x+16,y,0
