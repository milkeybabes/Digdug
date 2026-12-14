"""Native player and foreground tile routines, Rev 2 CPU1.
Reference: original dd1a.5/dd1a.6 opcodes, and MIT Rust translation
https://github.com/Suspence00/digdug-decomp (player and decomp modules).
No CPU interpreter; the original byte accumulator and tile address ordering remain.
"""
DIRS={0:(0,-1),2:(1,0),4:(0,1),6:(-1,0)}

def footprint(x,y,d):
    # CPU1 $1393/$13CB: leading edge, rotated tilemap, native coordinates.
    if d in (2,4): x,y=(x+6)&255,(y+6)&255
    a=0x3a0-(((x-0x11)&255)>>3)*32+(y>>3)
    return a,a-32,a+1,a-31

class Player:
    def __init__(self,scene):
        self.scene=scene
        self.x,self.y=scene.player
        self.direction=2; self.previous=2; self.acc=0; self.anim=0
        self.walking=True; self.sprite=6; self.flip=0; self.moving=False
        self.last_quad=footprint(self.x,self.y,self.direction)[0]
        self.score=0; self.dirt_count=0; self.dug=False; self.steps=0

    def read(self,a):
        return self.scene.v[a] if 0<=a<1024 else 0x0c
    def write(self,a,t):
        if 0<=a<1024: self.scene.v[a]=t
    def mark(self): self.dug=True

    def front(self,q,d):
        # CPU1 $140A: original early returns at perpendicular intersections.
        a,b,c,e=q
        if d in (0,4):
            pair=(c,e) if d==0 else (a,b)
            cross=(8,9); pens=(3,2); protect=(0x0c,0x8c,0x8d,0x8e,0x8f)
        else:
            pair=(a,c) if d==2 else (b,e)
            cross=(2,3); pens=(8,9); protect=(0x0c,0x8c,0x7e,0x8d,0x8e,0x8f)
        for i,(p,t) in enumerate(zip(pair,pens)):
            old=self.read(p)
            if old in cross:
                self.write(p,0x0c); return
            if old in protect:
                if i==1:return
                continue
            if old==0x7f:self.mark()
            self.write(p,0x8c if d in (0,4) and old==0x7e else t)

    def back(self,old,new):
        # $14EF/$157B: cap fresh earth even on reversal; preserve existing
        # tunnel tiles on reversal. The $1598 branch is intentional.
        a,b,c,e=footprint(self.x,self.y,old)
        pairs={0:((c,5),(e,4)),2:((a,6),(c,7)),4:((a,1),(b,0)),6:((b,10),(e,11))}
        reverse=old==((new+4)&7)
        for p,t in pairs[new]:
            val=self.read(p)
            # ROM $151F/$1539/$1551/$1566: BIT 0,A; JR Z skips write.
            # $157B SET 0 for fresh earth or existing end tiles; RES 0
            # for open tunnel tiles and reversals (except fresh earth).
            if val==0x7f:
                self.mark()
                cap=True
            else:
                cap=not reverse and val in (0,1,4,5,6,7,10,11)
            if cap:self.write(p,t)

    def carve(self,old,d):
        # CPU1 $130E: same tile update in gameplay and the title scene.
        q=footprint(self.x,self.y,d)
        self.walking=not any(self.read(p)==0x7f for p in q)
        if q[0]!=self.last_quad:
            self.front(q,d); self.front(q,d)
        if old!=d:self.back(old,d)
        # $15D3 overwrites the latched quad with the old direction's sample.
        self.last_quad=footprint(self.x,self.y,old)[0] if old!=d else q[0]

    def update(self,requested):
        self.moving=False; self.dug=False
        old=self.direction; self.previous=old
        # $1000, $118F: neutral stops; invalid turns retain old direction.
        d=old; changed=False
        if requested in DIRS:
            aligned=(self.x&15)==1 if requested in (0,4) else (self.y==8 if self.y<32 else (self.y&15)==0)
            if aligned:
                d=requested;changed=d!=old
                if changed and not getattr(self.scene,"is_demo",False):self.acc=2
            if self.y==8 and d==0:
                d=2; changed=d!=old; requested=None
        self.direction=d
        # $111F: use last tick's dirt contact, subtract modulo 256.
        update_sprite=requested not in DIRS
        if requested in DIRS:
            delta=0x50 if self.walking else 0x40
            carry=self.acc<delta; self.acc=(self.acc-delta)&255
            update_sprite=carry
            if carry and not changed:
                self.anim=(self.anim+1)&255
                dx,dy=DIRS[d]
                rock=((self.x+16*dx)&255,(self.y+16*dy)&255)
                nx,ny=(self.x+2*dx)&255,(self.y+2*dy)&255
                if rock not in self.scene.rocks and 0x11<=nx<=0xe1 and 8<=ny<=0xf0:
                    self.x,self.y=nx,ny; self.moving=True; self.steps+=1
        self.carve(old,d)
        # $104E: original sprite codes + tunnel offset and flip attributes.
        if update_sprite:
            self.sprite=(0 if d in (0,4) else 2)+(4 if self.walking else 0)+(1 if self.anim&1 and requested in DIRS and not changed else 0)
            self.flip=1 if d==4 else 2 if d==6 else 0
        # CPU0 $1D0D: dirt flags coalesce, 10 points every second event.
        if self.dug:
            if self.y<0x18:self.dirt_count=0
            else:
                self.dirt_count+=1
                if self.dirt_count==2:self.score+=10;self.dirt_count=0
        self.scene.player=(self.x,self.y)
        self.scene.player_sprite=self.sprite;self.scene.player_flip=self.flip
        self.scene.set_score(self.score)
