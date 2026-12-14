"""Single-player collision and death sequence, CPU0 $134E/$13A7/$0680-$0798.
Life reports GAME OVER to the cabinet, which handles scores and continue.
"""
from player import Player
import game_data as data
from enemy import Enemies
from pump import Pump

class Life:
    def __init__(self,scene,invincible=False):
        self.scene=scene;self.invincible=invincible;self.spares=2
        self.timer=0;self.ready=0;self.over=False;self.hidden=False;self.dying=False;self.rock_death=False
        self.entry=None

    def start_entry(self):
        """CPU0 $1B2E/$05C7, CPU1 $0117/$0487: first-life entrance."""
        s=self.scene
        # $18AC skips the pre-carved shaft on a player's first entry.
        s.v[0x202:0x211],s.v[0x222:0x231]=s.uncut_shaft
        score=s.control.score
        s.player=(0xb1,0x08);s.control=Player(s);s.control.score=score
        s.player_sprite=2;s.player_flip=0
        self.entry=[0,0,0x38]
        self.entry_ticks=(s.sound.duration(1)+1)//2
        self.ready=self.entry_ticks+0x78
        s.sound.request(1)

    def entry_tick(self):
        s=self.scene;p=s.control
        ptr,left,cmd=self.entry
        if left==0:
            cmd,hi,lo=data.ENTRY_SCRIPT[ptr];ptr+=1;left=(hi<<8)|lo
            if cmd==0xff or not left:
                self.entry=None;return
        left-=1;self.entry=[ptr,left,cmd]
        d=cmd&0xf
        # The final neutral command gives the native movement scheduler time
        # to finish the last grid step. In the original, the preceding right
        # command reaches the centre and turns without this extra tick.
        if d==8 and ptr==6:
            if p.y<0x80:d=4
            elif p.direction!=2:d=2
        score=p.score
        p.update(d if d in (0,2,4,6) else None)
        # $1D0D ignores the excavation-score flag during the start tune.
        p.score=score;p.dirt_count=0;s.set_score(score)
        self.entry_ticks-=1
        if self.entry_ticks<=0:self.entry=None

    def hit(self,monster=None):
        if self.invincible or self.dying or self.ready or self.over:return False
        s=self.scene;self.entry=None;self.dying=True;self.timer=0xa0
        s.sound.stop_all();s.sound_event(4)
        if monster is not None:
            monster.ghost=False;monster.code=0x24 if monster.fygar else 0x20;monster.color=2 if monster.fygar else 1
        s.pump.clear();s.pump.popping=None;s.pump.score_sprites=[]
        s.player_sprite=0x4d if s.control.direction&2 else 0x4c
        return True

    def collision(self):
        x,y=self.scene.player
        for m in self.scene.monsters.actors:
            if m.active and m.visible and not m.inflation and not m.crushed and abs(x-m.x)+abs(y-m.y)<10:
                if self.hit(m):return True
        return False

    def tick(self):
        """True when the regular gameplay tick should be skipped."""
        s=self.scene
        if self.over:return True
        if self.ready:
            if self.entry is not None:self.entry_tick()
            self.ready-=1;return True
        if not self.dying:return False
        self.timer-=1
        if not self.hidden:
            if self.timer==0x64:
                for m in s.monsters.actors:m.visible=False;m.fire_timer=0;m.flames=0
            codes={0x50:0x14,0x34:0x15,0x20:0x16,0x14:0x17}
            if self.timer==0x50:s.sound_event(5)
            if self.timer in codes:s.player_sprite=codes[self.timer]+(4 if s.control.direction&2 else 0)
            if self.timer==0x50 and self.rock_death:self.timer=0x22
            if self.timer==0:self.hidden=True;self.timer=0x3c
        elif self.timer<=0:
            if self.spares==0:self.over=True;s.sound_event(3);return True
            self.spares-=1;self.respawn()
        return True

    def respawn(self):
        s=self.scene;score=s.control.score
        alive={m.slot for m in s.monsters.actors if m.active and m.inflation!=4 and not m.crushed}
        s.monsters=Enemies(s,s.difficulty);s.monsters.actors=[m for m in s.monsters.actors if m.slot in alive]
        s.player=(0x71,0x80);s.player_sprite=2;s.player_flip=0
        s.control=Player(s);s.control.score=score;s.set_score(score);s.pump=Pump(s)
        self.draw_lives()
        s.escape_mode=False;s.speed_phase=0;s.progress.escape_age=0;s.progress.exit_open=False;s.progress.clock=0x1068;s.progress.accelerated=False;s.progress.bonus_visible=False;s.progress.bonus_collect=0
        self.dying=False;self.hidden=False;self.ready=0x78;self.rock_death=False;self.entry=None

    def draw_lives(self):
        for i in range(9):
            k=0x1d-2*i
            for q in (k,k-1,k+31,k+32):self.scene.v[q]=0x7f if i<self.spares else 0x0c

    def words(self):
        if self.over:
            return data.GAME_OVER_WORDS
        if self.ready:
            return [(0x69+getattr(self.scene,"player_number",1),0x0c,0x89,0x70,0)]+data.READY_WORDS
        return []
