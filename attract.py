"""Original CPU1 attract cutscene states 0–3 and 8. Native frame counters.
References: CPU1 $049B/$0522/$0D60/$0E4C/$1700; ROM sprite and text tables.
"""
import game_data as tables

class Cast:
    def __init__(self,a):
        self.a=a; self.state=0;self.age=0;self.done=False
        self.logo_y=0;self.actors=[[0xf1,0x10,0x20,1,2],[0xf1,0x10,0x24,0,2]]
        self.labels=[[0xf1,0x10,0x48+i,9,0] for i in range(4)]
        self.channels=[[0,0,0] for _ in range(6)]
        self.fire=[];self.player=None;self.cable=[];self.scores=[];self.text=[];self.wipe=0;self.steps=0
    def title_step(self):
        self.steps+=1
        for i,ch in enumerate(self.channels):
            if ch[1]==0:
                ch[2],ch[1]=tables.CAST_SCRIPTS[i][ch[0]];ch[0]+=1
            ch[1]=(ch[1]-1)&255;cmd=ch[2];m=(self.actors+self.labels)[i]
            if i==0:
                m[2]=0x20 if self.steps%8<2 else 0x21
                if cmd&0xf0:m[0]=(m[0]-2)&255
            elif i==1:
                m[2]=0x25 if not self.steps&4 else 0x24
                kind=cmd&0xf0
                if kind==0x10:m[0]=(m[0]-2)&255
                elif kind==0x30:m[3]=12 if cmd&1 else 2
                elif kind:
                    self.set_fire(cmd&15)
            elif cmd&0xf0:m[0]=(m[0]-2)&255
    def set_fire(self,n):
        m=self.actors[1];codes={1:(0x2c,),2:(0x2d,0x2e),3:(0x2f,0x30,0x31)}.get(n,())
        self.fire=[(c,5,m[0]-16*(i+1),m[1],2) for i,c in enumerate(codes)]
    def begin(self):
        self.state=1;self.age=0;self.fire=[]
    def col(self,v,dst,src,n):
        for i,b in enumerate(tables.CAST_TEXT[src][:n]):v[dst-0x8000+32*i]=b
    def step(self):
        self.age+=1;t=self.age
        if self.state==1:
            if t<5:self.logo_y+=4
            if 5<=t<9:
                for m in self.actors:m[1]+=4
            if t==9:self.actors[0][2]=0x23;self.actors[1][2]=0x27
            if 5<=t<0x37:
                for m in self.labels:m[1]+=4
            if t==0x72:
                self.state=2;self.age=0;self.actors=[];self.labels=[];self.fire=[]
                self.actors=[[0,0,0x20,1,0],[0,0,0x24,2,2]]
            return
    def tick(self):
        # State 2 $0E4C: wipe every other frame, and timed character labels.
        if self.state==1:self.step();return
        self.age+=1;t=self.age
        if self.state==2:
            # CPU1 state 2: BIT 0 / RET Z; odd ticks erase the next row.
            if t&1:self.wipe=min(32,self.wipe+1)
            for at,dst,src,n in [(7,0x819c,0xa72,7),(0xb,0x80fa,0xa8b,17),(0x15,0x80d5,0xaae,18),(0x23,0x816e,0xad2,9)]:
                if t==at:self.text.append((dst,src,n))
            if t==0x61:self.actors=[[0x52,0x90,0x20,1,0],[0xb2,0x90,0x24,2,2]]
            if t in (0x77,0x87,0x97):self.actors[1][3]=12
            if t in (0x7f,0x8f,0xb3):self.actors[1][3]=2
            if t in (0x97,0x9d,0xa3,0xb3):self.set_fire({0x97:1,0x9d:2,0xa3:3,0xb3:0}[t])
            if t==0xff:self.state=3;self.age=0;self.actors[0][4]=0;self.actors[1][4]=0
            return
        if self.state!=3:return
        if t==0x02:self.player=[0x82,0x90,6,0,2]
        if t in (0x3e,0x1a9):
            if self.player:self.player[2]=0x11;self.player[4]=2 if t==0x3e else 0
            self.cable=[[0x82,0x90,c,8,2 if t==0x3e else 0] for c in (0x37,0x37,0x36)]
        # Original tip, middle and root extension phases, $176E/$17E4.
        for start,sign in ((0x3e,-1),(0x1a9,1)):
            if start<t<(0x52 if sign==-1 else 0x1be) and self.cable:
                q=t-start
                for m in self.cable[(2 if q<9 else 1 if q<17 else 0):]:m[0]+=2*sign
        for at,idx,code,delta in [(0x52,0,0x23,(0,0)),(0x72,0,0x80,(-8,-4)),(0x92,0,0x81,(0,-3)),(0xb2,0,0x82,(0,0)),(0x1be,1,0x27,(0,0)),(0x1e2,1,0x83,(-8,-4)),(0x202,1,0x84,(0,-3)),(0x222,1,0x85,(0,0))]:
            if t==at:
                m=self.actors[idx];m[2]=code;m[0]+=delta[0];m[1]+=delta[1]
                if self.player:self.player[2]=0x0c if at in (0x52,0x1be) else 0x0d
                if at in (0xb2,0x222):self.cable=[]
        if t in (0x82,0xa2,0x1f2,0x212) and self.player:self.player[2]=0x0c
        if t in (0xc2,0x232):
            idx=0 if t==0xc2 else 1;self.actors[idx][0]=0;self.cable=[]
            data=tables.CAST_POINTS[idx]
            xs=(0x37,0x47,0x57,0x67,0x51) if idx==0 else (0x97,0xa7,0xb7,0xc7,0xb1)
            self.scores=[(data[i*2],data[i*2+1],x,0x90,0) for i,x in enumerate(xs)]
            if self.player:self.player[2]=6;self.player[4]=0
        if t in (0x16d,0x2de):self.scores=[]
        if t==0x31a:self.done=True
    def sprites(self):
        for m in self.actors+self.labels+([self.player] if self.player else [])+self.cable:
            x,y,c,col,flip=m
            if not x:continue
            if c&0x80:
                code=(c&0xc0)|((c&0x3f)<<2);rows=[[code+2,code],[code+3,code+1]]
                if flip&2:rows=[r[::-1] for r in rows]
                if flip&1:rows=rows[::-1]
                for j,r in enumerate(rows):
                    for i,b in enumerate(r):yield b,col,x+16*i,y+16*j,flip
            else:yield c,col,x,y,flip
        yield from self.fire;yield from self.scores
