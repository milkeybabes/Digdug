"""Native monster walking and ghosting, Rev 2 CPU0 $2348/$291F.
Source: original ROM tables and routines; Suspence00/digdug-decomp (MIT).
Fire, inflation and escape integrated.
"""
from dataclasses import dataclass
import game_data as data
from player import DIRS, footprint

VERT={2,3,0x7e,0x8e,0x8f,0x0c,0x8c}
HORZ={8,9,0x8d,0x7e,0x0c,0x8c}

@dataclass
class Monster:
    slot:int
    x:int
    y:int
    direction:int=0
    acc:int=0
    anim:int=0
    flip:int=0
    ghost:bool=False
    ghost_delay:int=0
    target:tuple|None=None
    turns:int=0
    active:bool=True
    inflation:int=0
    deflate:int=0
    visible:bool=True
    code:int=0x20
    color:int=1
    fire_timer:int=0
    fire_clearance:int=3
    flames:int=0
    crushed:bool=False

    def __post_init__(self):
        self.turns=(2-2*self.slot)&255 # $0500 staggered slot counters
        if self.fygar:self.code,self.color=0x24,2

    @property
    def fygar(self):return self.slot>=4

    def sprite(self):
        # $2339 sprite update precedes movement; animation is on slot ticks.
        if self.fire_timer:return
        self.anim=(self.anim+1)&255
        if self.ghost:
            self.code=(0x2a if self.fygar else 0x28)+int((self.anim&15)<8);self.color=3
        else:
            self.code=(0x24 if self.fygar else 0x20)+int((self.anim&(7 if self.fygar else 15))>=4)
            self.color=2 if self.fygar else 1
            if self.direction in (2,6):self.flip=2 if self.direction==6 else 0

class Enemies:
    def __init__(self,scene,difficulty=1):
        self.scene=scene; self.actors=[Monster(*e) for e in scene.enemies]; self.frame=0;self.seed=0
        idx=16*difficulty+min(scene.round,15)-1
        self.base=min(255,data.BASE_SPEEDS[idx]+max(0,scene.round-30))
        self.speeds=[data.ENEMY_SPEEDS[i][idx] for i in range(6)]

    def random(self):
        # $1CF8 16-bit LCG.
        self.seed=(5*self.seed+1)&65535;return self.seed&255

    def tile(self,a):return self.scene.v[a] if 0<=a<1024 else 0x7f

    def walkable(self,m,d):
        # $2DA8/$2E42/$2E84: two current and two next foreground tiles.
        if d==4 and self.scene.escape_mode:return False
        a,b,c,e=footprint(m.x,m.y,0)
        cells={0:(a,b,a-1,b-1),2:(b,e,b-32,e-32),4:(c,e,c+1,e+1),6:(a,c,a+32,c+32)}[d]
        valid=VERT if d in (0,4) else HORZ
        return all(self.tile(p) in valid for p in cells)

    def enter_ghost(self,m):
        # $2C71.
        m.ghost=True;m.ghost_delay=0x28;m.direction=(m.direction+2)&7;m.turns=3;m.target=None

    def step(self,m):
        if self.scene.escape_mode:
            if m.y==8:m.direction=6
            elif m.direction==4:self.enter_ghost(m);return
        dx,dy=DIRS[m.direction];m.x=(m.x+2*dx)&255;m.y=(m.y+2*dy)&255

    def ghost_step(self,m):
        # $2354-$2520: cooldown, fractional movement, target latch, re-entry.
        if m.ghost_delay:m.ghost_delay-=1
        carry=m.acc<self.base;m.acc=(m.acc-self.base)&255
        if not carry:return
        if m.x==1:m.active=False;return
        r=self.random(); px,py=self.scene.player
        if not self.scene.escape_mode and m.target is None and abs(px-m.x)<32 and abs(py-m.y)<32:m.target=(px,py)
        tx,ty=(0x21,8) if self.scene.escape_mode else (m.target or (px,py)); vertical=False
        if r&2:
            if ty!=m.y:m.y=(m.y+(2 if ty>m.y else -2))&255;vertical=True
        elif tx!=m.x:m.x=(m.x+(2 if tx>m.x else -2))&255
        if m.ghost_delay:return
        for axis in (vertical,not vertical):
            aligned=(m.y==8 if m.y<32 else m.y%16==0) if axis else m.x%16==1
            if aligned and all((self.tile(p)&127)<16 or (self.tile(p)&127)==0x7e for p in footprint(m.x,m.y,0)):
                m.ghost=False;m.target=None
                if axis:m.x=((m.x&0xf0)+(17 if m.x&15>=8 else 1))&255
                else:m.y=8 if m.y<22 else ((m.y&0xf0)+(16 if m.y<32 or m.y&15>=8 else 0))&255
                return

    def fire_clearance(self,m):
        # $2ED4: inspect pairs of tiles at 16-pixel intervals.
        a,b,c,e=footprint(m.x,m.y,0)
        p,q,delta=(a,c,-64) if m.direction==2 else (b,e,64)
        valid={0x8c,0x7e,9,8,0x0c,2,0x8d,3}
        remaining=3
        for _ in range(3):
            p+=delta;q+=delta
            if self.tile(p) not in valid or self.tile(q) not in valid:break
            remaining-=1
        return remaining

    def fire_step(self,m):
        # $2AA4: timer serviced at normal movement carry, not every frame.
        m.fire_timer-=1;t=m.fire_timer
        if t in (5,9,13):m.color=0x0c;m.flames=0
        elif t in (7,11):m.color=2;m.flames=0
        elif t==m.fire_clearance:m.fire_timer=0;m.flames=0
        elif t==4 or (t==3 and m.fire_clearance==2):m.flames=1
        elif t in (2,3) and m.fire_clearance<=1:m.flames=2 if t==3 or m.fire_clearance==1 else 3
        elif t==1 and m.fire_clearance==0:m.flames=3
        if m.flames:
            if t==4:self.scene.sound_event(14,True)
            x=m.x+(16*m.flames if m.direction==2 else -16*m.flames)
            px,py=self.scene.player
            if abs(x-px)<11 and abs(m.y-py)<11:self.scene.life.hit()

    def fire_sprites(self,m):
        if not m.flames or m.inflation or not m.visible:return []
        codes={1:(0x2c,),2:(0x2d,0x2e),3:(0x2f,0x30,0x31)}[m.flames]
        return [(c,5,m.x+(i+1)*(16 if m.direction==2 else -16),m.y,0 if m.direction==2 else 2) for i,c in enumerate(codes)]

    def walking_step(self,m):
        # $294A-$29D1: original difficulty tables, surface and downhill speeds.
        speed=min(255,self.base+(10 if m.fygar else 0)) if m.y==8 else self.speeds[(3 if m.fygar else 0)+self.scene.speed_phase]
        if m.direction==4 and (self.scene.round>=4 or self.scene.is_demo):
            speed=(speed+data.DOWNHILL_BONUS)&255
            if speed<40:speed=255
        carry=m.acc<speed;m.acc=(m.acc-speed)&255
        if not carry:return
        if m.x==1:m.active=False;return
        ax=m.x%16==1;ay=m.y==8 if m.y<32 else m.y%16==0
        if not ax and not ay:self.enter_ghost(m);return
        if not ax or not ay:self.step(m);return
        # $2A07-$2C27: horizontal fire at aligned tunnel positions.
        if m.fygar and m.direction in (2,6) and 0x22<=m.x<0xd1:
            clearance=self.fire_clearance(m)
            if clearance!=3:
                m.fire_clearance=clearance
                if m.fire_timer:self.fire_step(m);return
                prob=data.FIRE_PROBABILITIES[min(self.scene.round,15)-1]
                px,py=self.scene.player
                if abs(px-m.x)<60 and abs(py-m.y)<60:prob=(prob<<2)&255
                if self.random()<prob:m.fire_timer=0x0e;return
            elif m.fire_timer:m.fire_timer=0;m.flames=0
        # $2C28-$2C70: PRNG axis priority, non-reversing pursuit, straight,
        # alternate turns then reversal; dead ends eventually trigger ghosting.
        px,py=self.scene.player;old=m.direction;reverse=(old+4)&7
        if self.scene.escape_mode and not m.fygar:px,py=0,8
        horiz=(2 if px>=m.x else 6) if m.fygar or px!=m.x else None
        vert=(4 if py>=m.y else 0) if m.fygar or py!=m.y else None
        candidates=(horiz,vert) if not self.random()&1 else (vert,horiz)
        d=next((v for v in candidates if v is not None and v!=reverse and self.walkable(m,v)),None)
        if d is None and self.walkable(m,old):d=old
        if d is None:
            if self.random()&15<10:
                if self.walkable(m,(old-2)&7):d=(old-2)&7;m.turns=3
                elif self.walkable(m,(old+2)&7):d=(old+2)&7;m.turns=(m.turns+1)&255
            if d is None and self.walkable(m,reverse):d=reverse;m.turns=(m.turns+1)&255
        if d is None or 6<=m.turns<192:self.enter_ghost(m);return
        m.direction=d;self.step(m)

    def update(self,freeze=False):
        # $1F00: Pooka slots on even ticks, Fygar slots on odd ticks.
        for m in self.actors:
            if m.active and (m.slot>=4)==bool(self.frame&1):
                if m.crushed:continue
                if self.scene.pump.actor_tick(m):m.fire_timer=0;m.flames=0;continue
                if freeze:continue
                m.sprite()
                if m.ghost:self.ghost_step(m)
                else:self.walking_step(m)
        self.frame+=1
