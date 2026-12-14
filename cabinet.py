"""Native cabinet shell. Original CPU1 demo input tables and title sprite data.
"""
import game_data as data
from attract import Cast
from highscore import Scores, CODES, table, entry_screen, congratulations

class DemoInput:
    def __init__(self,a,index):
        self.script=data.DEMO_SCRIPTS[index%2];self.ptr=0;self.end=len(self.script);self.left=0;self.count=126;self.cmd=0x38;self.done=False
    def step(self):
        if self.done:return None,False
        if not self.left:
            if not self.count or self.ptr>=self.end:self.done=True;return None,False
            self.cmd,hi,lo=self.script[self.ptr];self.left=(hi<<8)|lo;self.ptr+=1;self.count-=1
            if not self.left:self.done=True;return None,False
        self.left-=1
        d=self.cmd&15
        return (d if d in (0,2,4,6) else None),not bool(self.cmd&0x20)

class Cabinet:
    def __init__(self,scene_type,a,options):
        self.scene_type=scene_type;self.a=a;self.o=options;self.credits=0;self.scores=Scores(a,getattr(options,"scores_file",None));self.high=self.scores.rows[0].score;self.last=[0,0];self.demo_index=0;self.demo_display_round=1;self.players=[];self.active=0;self.finished=set();self.mode='title';self.age=0;self.demo=None;self.scene=self.new_scene();self.sound=self.scene.sound;self.init_title()
        if options.direct:self.start(1,free=True)
        elif getattr(options,"demo_sequence",None):
            self.demo_index=options.demo_sequence-1;self.begin_demo()
    def init_title(self):
        from player import Player, footprint
        from types import SimpleNamespace
        # CPU1 state 0 $059C / $0BF6: independent title-scene VRAM and actor.
        self.tv=bytearray([0x7f])*1024;self.tactor=SimpleNamespace(v=self.tv,player=(0xf1,0x10))
        self.tplayer=Player(self.tactor);self.tplayer.direction=6;self.tplayer.last_quad=footprint(0xf1,0x10,6)[0]
        self.tptr=0;self.tremain=0;self.tcmd=0;self.tacc=1;self.tsteps=0;self.tdone=False
        self.tactor.set_score=lambda score:None
        self.cast=Cast(self.a);self.best_age=0
    def title_step(self):
        from player import DIRS,footprint
        if self.tdone:return
        old=self.tacc;self.tacc=(old-data.TITLE_SPEED)&255
        if old>=data.TITLE_SPEED:return
        if not self.tremain:
            self.tcmd,self.tremain=data.TITLE_SCRIPT[self.tptr];self.tptr+=1
            if self.tcmd&0xf0==0x20:self.tdone=True;return
            if self.tremain==9:
                # CPU1 $08A9: close the right surface opening after the final ascent.
                for k in (0x82,0xa2,0x83,0xa3):self.tv[k]=0x8c
        self.tremain=(self.tremain-1)&255
        self.cast.title_step()
        if self.tcmd&0xf0!=0x10:return
        p=self.tplayer;d=(0,2,4,6)[self.tcmd&3];old=p.direction;p.direction=d
        dx,dy=DIRS[d];p.x=(p.x+dx*2)&255;p.y=(p.y+dy*2)&255
        self.tsteps+=1
        # CPU1 $0C4F: the attract script has four explicit tile writes
        # independent of the shared tunnel routine. These preserve the sky
        # and round the outer bottom corners of the title excavation.
        if d==0:self.tv[0x8b]=0x04
        elif d==2:self.tv[0x36b]=0x05
        elif d==4:
            for k in (0x363,0x343,0x362,0x342):self.tv[k]=0x8c
        if p.y!=0x10:p.carve(old,d)
        p.sprite=(0 if d in (0,4) else 2)+(4 if p.y==0x10 else 0)+(self.tsteps&1);p.flip=1 if d==4 else 2 if d==6 else 0
    def new_scene(self,round_no=None):
        o=self.o
        return self.scene_type(self.a,o.round if round_no is None else round_no,o.map,o.difficulty,o.invincible,o.lives,o.bonus_dip)
    def title(self):
        self.scene_type.tile.cache_clear();self.scene=self.new_scene();self.sound=self.scene.sound;self.mode='title';self.age=0;self.players=[];self.demo=None;self.init_title()
    def coin(self):
        if self.credits<99:self.credits+=1;self.sound.request(0)
        if self.mode in ('demo','best'):
            self.title();self.sound.request(0)
    def start(self,n,free=False,pump=False):
        if self.mode=='continue' and not self.credits:return False
        continuing=self.mode=='continue' and pump and not free
        rounds=[p.round for p in self.players] if continuing else []
        if self.mode in ('game','initials','congrats','score_result') or (not free and self.credits<n):return False
        if not free:self.credits-=n
        self.scene_type.tile.cache_clear();self.players=[self.new_scene(rounds[i] if i<len(rounds) else (1 if continuing else None)) for i in range(n)];self.finished=set();self.ranked=set();self.started=set();self.active=0;self.last=[0,0];self.mode='game';self.age=0;self.activate(0,True);return True
    def activate(self,i,first=False):
        self.active=i;self.scene=self.players[i];self.sound=self.scene.sound;self.sound.stop_all()
        if i not in self.started:
            self.started.add(i);self.scene.life.start_entry()
        else:self.scene.life.ready=0x78
    def begin_demo(self):
        self.scene_type.tile.cache_clear();self.scene=self.scene_type(self.a,3,0,2,False,self.o.lives,self.o.bonus_dip)
        # $17F8 presets internal round 2; $19A3 advances it to 3.
        # The demo HUD displays saved real-game round ($9A05), not that index.
        self.scene.v[0x23]=0x10+self.demo_display_round%10
        self.scene.v[0x24]=0x10+(self.demo_display_round//10)%10 if self.demo_display_round%100>=10 else 0x7f
        self.scene.show_flowers=False;self.scene.is_demo=True
        self.scene.life.invincible=False;self.sound=self.scene.sound;self.demo=DemoInput(self.a,self.demo_index);self.demo_index+=1;self.mode='demo';self.age=0
    def end_player(self):
        if len(self.finished)==len(self.players):
            if getattr(self.o,'allow_continue',True):
                self.mode='continue';self.age=0;self.sound.stop_all()
            else:self.title()
        else:self.activate(1-self.active);self.mode='game'
    def begin_score(self):
        s=self.scene;score=s.control.score
        self.ranked.add(self.active)
        self.entry_rank=self.scores.insert(score,s.round)
        if self.entry_rank is None:self.end_player();return
        self.entry_chars=[0x37]*3;self.entry_index=0;self.entry_idle=0;self.entry_dir=None;self.entry_repeat=0;self.entry_fire=True
        self.sound.stop_all();self.age=0
        self.mode='congrats' if self.entry_rank==0 else 'initials'
        self.sound.request(2 if self.mode=='congrats' else 20)
    def score_tick(self,direction,pump):
        if self.mode=='congrats':
            if self.age>=(self.sound.duration(2)+1)//2+60:
                self.mode='initials';self.age=0;self.sound.request(20)
            return self.sound.frame(False,False)
        if self.mode=='score_result':
            if self.age>=255:self.end_player()
            return self.sound.frame(False,False)
        if not self.sound.active(20):self.sound.request(20)
        self.entry_idle+=1
        if direction not in (2,6):self.entry_dir=None;self.entry_repeat=0
        else:
            if direction!=self.entry_dir:self.entry_dir=direction;self.entry_repeat=3
            self.entry_repeat-=1
            if self.entry_repeat<=0:
                i=self.entry_index;self.entry_chars[i]=CODES[(CODES.index(self.entry_chars[i])+(1 if direction==2 else -1))%len(CODES)];self.entry_repeat=16;self.entry_idle=0
        if (pump and not self.entry_fire) or self.entry_idle>=40*32:
            self.scores.rows[self.entry_rank].initials[self.entry_index]=self.entry_chars[self.entry_index]
            self.entry_index+=1;self.entry_idle=0
            if self.entry_index==3:
                self.scores.save();self.sound.stop_all();self.sound.request(20);self.mode='score_result';self.age=0
        self.entry_fire=pump
        return self.sound.frame(False,False)
    def update(self,direction=None,pump=False):
        self.age+=1
        if self.mode in ('initials','congrats','score_result'):return self.score_tick(direction,pump)
        if self.mode=='title':
            # CPU1 state 0 title stream; credit holds the start screen.
            if not self.credits:
                if not self.tdone:
                    self.title_step()
                    if self.tdone:self.cast.begin()
                else:
                    self.cast.tick()
                    if self.cast.done:self.begin_demo()
            return self.sound.frame(False,False)
        if self.mode=='demo':
            was_dying=self.scene.life.dying
            if was_dying:direction,pump=None,False
            else:direction,pump=self.demo.step()
            self.scene.tick(direction,pump,pump_pressed=not was_dying and not bool(self.demo.cmd&0x10) and not self.demo.done)
            # Demo does not alter live scores/credits; no player music.
            if self.demo.done or self.scene.life.over or (was_dying and (self.scene.life.hidden or not self.scene.life.dying)) or self.scene.escape_mode or self.scene.round!=3:
                self.mode='best';self.age=0;self.sound.stop_all();return self.sound.frame(False,False)
            for i in (0,1,2,3,4,5,6,7,8,9,14,16,17,18,19):
                self.sound.pending.discard(i);self.sound.tracks.pop(i,None)
            return self.sound.frame(False,False)
        if self.mode=='continue':
            # $1E17: $173A -> $1600 after two ticks, then BCD seconds at 60 ticks.
            if self.age>=2+17*60:self.title()
            return self.sound.frame(False,False)
        if self.mode=='best':
            if self.age>=255:self.title()
            return self.sound.frame(False,False)
        s=self.scene;old_dying=s.life.dying
        s.tick(direction,pump,self.o.freeze_enemies)
        self.sound=s.sound
        if self.active==0:self.demo_display_round=s.round
        self.last[self.active]=s.control.score;self.high=max(self.high,s.control.score)
        if s.life.over:
            if self.active not in self.finished:
                self.finished.add(self.active);self.age=0
                # $08B0 requests $9A83; finish this tune before leaving GAME OVER.
                self.sound.stop_all();self.sound.request(3)
            if self.age>=65 and not self.sound.active(3):
                if self.active not in self.ranked:self.begin_score()
                else:self.end_player()
                return self.sound.frame(False,False)
        elif old_dying and not s.life.dying and len(self.players)==2 and 1-self.active not in self.finished:
            other=1-self.active;self.activate(other);return self.sound.frame(False,False)
        walking=direction is not None and not (s.life.ready or s.life.dying or s.life.over or s.progress.clear_timer or s.pump.active or s.pump.target is not None)
        return self.sound.frame(walking,not (s.life.ready or s.life.dying or s.life.over or s.progress.clear_timer))
    def render(self):
        from digdug import W,H,address
        a=self.a
        if self.mode not in ('title','best','initials','congrats','score_result','continue'):
            s=self.scene
            # Render both independent scores; active player indicator blinks.
            v=s.v;old=v[:]
            try:
                if self.mode=='game':
                    self.score(v,0x3f2,self.high)
                    self.score(v,0x3fc,self.last[0]);self.score(v,0x3e9,self.last[1]) if len(self.players)==2 else None
                    if len(self.players)==2:
                        for i,b in enumerate(data.P2_LABEL):v[0x3c7-i]=b
                    if self.age&32:
                        k=0x3da if self.active==0 else 0x3c7
                        for i in range(3):v[k-i]=0x8c
                    s.player_number=self.active+1
                # CPU0 $0AC2 -> $0C22 -> $1845: demo uses the gameplay lives HUD,
                # not the title/credit screen writer $15DB.
                return s.render()
            finally:v[:]=old
        credit_screen=self.mode=='title' and self.credits
        special=self.mode in ('initials','congrats','score_result','continue')
        v=bytearray([0x7f])*1024 if credit_screen or self.mode!='title' or self.cast.state>=1 else self.tv[:]
        if not self.credits and self.mode=='title' and self.cast.state in (1,2):
            # CPU1 state 1 ($06A4): disable background, paint solid yellow
            # and blue sky, then open a 24-column x 8-row black logo window.
            for k in range(0x40,0x3c0):v[k]=0x8c if k%32<4 else 0x7d
            for y in range(8):
                for x in range(24):v[0x84+y+32*x]=0x7f
            # State 2 ($0E4C family): wipe upward, one row per two ticks.
            # $865A starts at $805F, ending at $803F (32 rows).
            if self.cast.state==2:
                for y in range(32-self.cast.wipe,32):
                    for x in range(28):v[0x40+y+32*x]=0x7f

        for i,b in enumerate(data.HIGH_LABEL):v[0x3d4-i]=b
        for i,b in enumerate(data.P1_LABEL):v[0x3da-i]=b
        self.score(v,0x3fc,self.last[0],0x0c);self.score(v,0x3f2,self.high,0x0c)
        if self.mode in ('title','continue'):self.credit(v,self.credits)
        for i,b in enumerate(data.ROUND_LABEL):v[8-i]=b
        v[0x23]=0x10+self.demo_display_round%10
        v[0x24]=0x10+(self.demo_display_round//10)%10 if self.demo_display_round%100>=10 else 0x7f
        if self.mode in ('best','score_result'):
            if self.mode=='best':self.cast.col(v,0x812b,0x850,14)
            table(v,self.scores.rows)
        elif self.mode=='initials':entry_screen(v,self.scores.rows,self.entry_rank,self.entry_chars,self.entry_index,self.age)
        elif self.mode=='congrats':congratulations(v,self.scores.rows[self.entry_rank].score,self.age)
        elif self.mode=='title' and not self.credits and self.cast.state>=2:
            for args in self.cast.text:self.cast.col(v,*args)
        def col(dst,src,n):
            for i,b in enumerate(data.CABINET_TEXT[src][:n]):v[dst-0x8000+32*i]=b
        if self.mode=='continue':
            # Original CPU0 $1E17-$1EFF and tile strings $1D4F-$1DEB.
            for dst,src,n in ((0x8257,0x1d68,4),(0x80d4,0x1d6c,20),
                              (0x8292,0x1d96,6),(0x80ce,0x1d80,22),(0x806c,0x1d4f,25)):
                col(dst,src,n)
            tick=(self.age-2)%60 if self.age>=2 else 58+self.age
            remaining=max(0,16-max(0,self.age-2)//60)
            col(0x80e6,0x1daf if tick<30 else 0x1d9c,19)
            v[0x1d7]=0x50+remaining%10;v[0x1f7]=0x50+remaining//10
            if self.credits<2:
                col(0x812a,0x1dc2,15)
                if self.credits==1:col(0x8130,0x1ddf,13)
            else:
                col(0x8110,0x1dd1,14);col(0x812a,0x1daf,15)
        # CPU0 $0B03 / $1606 / $1625 / $1640: normal push-start screen.
        if credit_screen:
            from bonus import BonusLife
            col(0x812d,0x306f if self.credits==1 else 0x307c,13 if self.credits==1 else 14)
            col(0x80fa,0x308a,17);col(0x819c,0x309b,8);col(0x80ea,0x30a3,17)
            b=BonusLife(self.o.lives,self.o.bonus_dip)
            for threshold,dst,src in ((b.first,0x80b1,0x30b4),(b.second,0x80b4,0x30c8),(b.interval,0x80b7,0x30dc)):
                if threshold:
                    col(dst,src,20);n=threshold//1000
                    v[dst+0x100-0x8000]=0x50+n%10
                    v[dst+0x120-0x8000]=0x50+n//10 if n>=10 else 0x7f
        # Original ten 32x32 title sprites, codes and positions $05A2.
        # Display them with the original playfield-3 background on zero credits.
        pix=bytearray(W*H*3);bg_enable=not self.credits and self.mode=='title' and self.cast.state==0
        for row in range(36):
            for c in range(28):
                k=address(row,c);fg=v[k];bg=a.maps[3*1024+k];fc=((fg>>4)&14)|((fg>>3)&2)
                if bg_enable:tile=self.scene.tile(bg,fg,bg>>4)
                else:tile=b''.join(bytes(a.pal[fc]) if f else b'\0\0\0' for f in a.chars[fg&127])
                for y in range(8):
                    p=((row*8+y)*W+c*8)*3;pix[p:p+24]=tile[y*24:y*24+24]
        if not credit_screen and not special:
            def sprite(code,color,x,y,flip=0):
                x-=17;y+=16
                for j in range(16):
                    for i in range(16):
                        if 0<=x+i<W and 16<=y+j<H-16:
                            pen=a.sprites[code][(15-j if flip&1 else j)*16+(15-i if flip&2 else i)];p=a.sc[color*4+pen]
                            if p!=31:
                                q=((y+j)*W+x+i)*3;pix[q:q+3]=bytes(a.pal[p])
            for k in range(10):
                x,y=data.LOGO_POSITIONS[k];code=0x80+4*(6+k)
                for j,rr in enumerate(((2,0),(3,1))):
                    for i,b in enumerate(rr):sprite(code+b,11,x+16*i,y+16*j+(0 if self.mode=='best' else self.cast.logo_y))
            if self.mode!='best':
                if self.cast.state<=1:
                    for i in range(0,24,2):
                        x,y=data.TITLE_ACTOR_POSITIONS[i//2];c,col=data.TITLE_ACTOR_CODES[i//2]
                        base=(c&0xc0)|((c&0x3f)<<2)
                        for j,row in enumerate(((2,0),(3,1))):
                            for k,b in enumerate(row):sprite(base+b,col,x+16*k,y+16*j)
                    p=self.tplayer
                    if p.y!=0x10:sprite(0x38,6,p.x,p.y)
                    sprite(p.sprite,0,p.x,p.y,p.flip)
                for args in self.cast.sprites():sprite(*args)
        return bytes(pix)
    def score(self,v,k,score,blank=0x8c):
        # CPU0 $14FF: CP $8C / CP $0C preserves the selected blank tile.
        # Blue playfield HUD uses $8C; black-background screens use $0C.
        digits=f'{score%1000000:06d}';digits=digits[:-2].lstrip('0').rjust(4,' ')+digits[-2:]
        for i,d in enumerate(digits):v[k-i]=blank if d==' ' else 0x10+int(d)
    def credit(self,v,n):
        v[0x16:0x1c]=bytes(data.CREDIT_LABEL);v[0x13]=0x10+n%10;v[0x14]=0x10+n//10 if n>=10 else 0x7f
