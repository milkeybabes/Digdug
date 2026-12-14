"""Native harpoon/pump routines, CPU0 $0DA2-$1209, $2531; CPU1 $0253/$040E.
Reference: Namco Rev 2 ROM tables, MIT digdug-decomp translation.
Actor coordinates remain unshifted; inflated sprite offsets are explicit.
"""
from player import DIRS, footprint
import game_data as tables

class Pump:
    def __init__(self,scene):
        self.scene=scene; self.held=False; self.active=False; self.target=None
        self.direction=2; self.timer=0; self.cycle=0; self.armed=False
        self.segments=[]; self.detach_wait=0; self.score_sprites=[]
        self.popping=None

    def clear(self):
        self.active=False; self.target=None; self.segments=[]; self.cycle=0
        self.armed=False; self.detach_wait=0

    def launch(self):
        self.active=True; self.direction=self.scene.control.direction;self.timer=0x36 if self.scene.is_demo else 0x32
        self.segments=[self.scene.player]*4
        self.scene.sound_event(15,True)

    def deflate_time(self):
        return tables.DEFLATE_TIMES[min(self.scene.round,15)-1]

    def advance_cable(self):
        self.timer=(self.timer-2)&255
        dx,dy=DIRS[self.direction]
        for i in range(2 if self.timer>=0x22 else 1 if self.timer>=0x12 else 0,3):
            x,y=self.segments[i];self.segments[i]=((x+2*dx)&255,(y+2*dy)&255)

    def clear_path(self):
        x,y=self.segments[2]; a,b,c,e=footprint(x,y,0)
        pair={0:(a,b),2:(b,e),4:(c,e),6:(a,c)}[self.direction]
        valid=(8,9,0x8d,0x7e,0x0c,0x8c) if self.direction&2 else (2,3,0x8d,0x7e,0x0c,0x8c)
        return y>=8 and all(self.scene.control.read(p)!=0x7f if self.timer>=0x2c else self.scene.control.read(p) in valid for p in pair)

    def hit(self,m):
        # $10E0 16/32 pixel hitbox, unsigned byte comparisons.
        x,y=self.segments[2];mx,my=m.x,m.y;d=self.direction
        if m.inflation>=2:
            mx-=8;my-=4 if m.inflation==2 else 8
            if d&2:
                return ((y-my+7)&255)<18 and ((x-mx+(16 if d==2 else 0)-7)&255)<18
            return ((x-mx+3)&255)<18 and ((y-my+(16 if d==4 else 0)-3)&255)<18
        if d&2:
            return ((y-my+8)&255)<12 and (((~(x-mx) if d==2 else x-mx)-2)&255)<12
        return ((x-mx+8)&255)<12 and (((~(y-my) if d==4 else y-my)-2)&255)<12

    def inflate(self,m):
        if m.inflation>=4:return
        m.deflate=self.deflate_time();m.inflation+=1
        self.scene.sound_event(16,True)
        if m.inflation==4:
            m.deflate=0x16;self.popping=m;self.segments=[];self.scene.sound_event(11)
            # $0E9F: depth-dependent BCD score table. Stage 3 Y shift is -8.
            y=(m.y-8)&255
            depth=((y-8 if y>=0x20 else y)>>6)&3
            horiz=m.fygar and bool(self.direction&2)
            index=4+depth if horiz else depth
            score=tables.ENEMY_POINTS[index]
            self.scene.control.score+=score;self.scene.set_score(self.scene.control.score)
            self.score_sprites=[((0x3b,0x3d,0x3e,0x3f) if horiz else (0x39,0x3a,0x3b,0x3c))[depth],m.x-8,m.y-1]

    def actor_tick(self,m):
        if not m.inflation:return False
        m.deflate-=1
        if m.inflation==4:
            if m.deflate==0x0d:
                m.visible=False
                if self.target is m:self.clear()
            if m.deflate<=0:
                m.active=False;m.inflation=0;self.popping=None;self.score_sprites=[]
            return True
        if m.deflate<=0:
            m.inflation-=1;m.deflate=self.deflate_time()
            if m.inflation==0 and self.target is m:self.clear()
        return True

    def update(self,held,direction,pressed=None):
        # CPU0 $0DA2: new harpoon checks active-low bit 4, pumping checks bit 5.
        # Physical keyboard derives the edge; demo ROM supplies both explicitly.
        if pressed is None:pressed=held and not self.held
        self.held=held
        if self.target is not None:
            if self.target.inflation==4:return False
            if not held and direction in DIRS:
                self.detach_wait+=1
                if self.detach_wait>=2:self.clear();return True
            else:self.detach_wait=0
            # $0E34: arming latch and 31-tick repeat, inflation at phase 9.
            if not self.armed:
                self.cycle=0;self.armed=held
            else:
                self.cycle+=1
                if self.cycle==9:self.inflate(self.target)
                if self.cycle>=31:self.cycle=0
                if self.cycle>=18 and not held:self.armed=False
            return False
        if self.active:
            # CPU0 $0DEE: demo pre-launch dwell, one decrement per frame.
            if self.timer>=0x33:
                self.timer-=1
                return True
            if self.timer<6 or not self.clear_path():self.clear();return True
            self.advance_cable()
            if self.segments[2][1]>=0xf2:self.clear();return True
            for m in self.scene.monsters.actors:
                if m.active and not m.crushed and m.inflation<4 and self.hit(m):
                    self.target=m;self.active=False;self.inflate(m)
                    if self.segments:self.advance_cable();self.advance_cable()
                    return False
            return True
        if pressed and self.popping is None:self.launch()
        return True

    def sprites(self):
        if not self.segments:return []
        horizontal=bool(self.direction&2);flip=1 if self.direction==4 else 2 if self.direction==6 else 0
        data=tables.HARPOON_HORIZONTAL if horizontal else tables.HARPOON_VERTICAL
        return [(data[2*i],data[2*i+1],x,y,flip) for i,(x,y) in enumerate(self.segments[:3])]

    def player_pose(self):
        if self.target is not None:
            h=bool(self.direction&2);phase=9<=self.cycle<18
            return ((0x0f if phase else 0x0e) if h else (0x0b if phase else 0x0a), (0x0d if phase else 0x0c) if h else (0x09 if phase else 0x08))
        if self.active:return (None,0x11 if self.direction&2 else 0x10)
        return (None,None)
