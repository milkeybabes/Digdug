"""CPU1 $1251/$1967, $1B1E, CPU0 $0949-$09E5: escape, bonus and round state.
Round-complete delay uses CPU2 track $08 stream duration.
"""
import game_data as data

class Progression:
    def __init__(self,scene):
        self.scene=scene;self.clock=0x1068;self.accelerated=False
        self.escape_age=0;self.exit_open=False;self.clear_timer=0
        self.bonus_started=False;self.bonus_age=0;self.bonus_visible=False;self.bonus_collect=0
        i=min(scene.round,18)-1
        self.bonus_code,self.bonus_color,bcd,self.bonus_score_code=data.VEGGIES[i]
        self.bonus_points=100*((bcd>>4)*10+(bcd&15))

    def update(self):
        s=self.scene
        alive=sum(m.active and m.inflation!=4 for m in s.monsters.actors)
        # CPU1 $1251: shortened timer when only a few enemies remain, then speed-up.
        if self.clock==0x960:s.speed_phase=1
        if self.clock==0:s.speed_phase=2
        else:self.clock-=1
        if not self.accelerated and alive and alive<min(8,2+s.round//4):
            self.clock=0x104;self.accelerated=True
        # $1967: last monster triggers escape, left exit opens after 30 ticks.
        if not s.escape_mode and alive==1:s.escape_mode=True;self.escape_age=0
        elif s.escape_mode and not self.exit_open:
            self.escape_age+=1
            if self.escape_age>=32:
                for k in (0x3a1,0x3c1,0x3c2,0x3e1,0x3e2):s.v[k]=0x7e
                if s.v[0x3a2] in (0x0e,0x0f):s.v[0x3a2]=0x7e
                self.exit_open=True;s.sound_event(6)
        # $8799 is latched after the second rock completes its shatter sequence.
        if not self.bonus_started and s.rock_logic.dropped>=2:
            self.bonus_started=True;self.bonus_visible=True;self.bonus_age=0
        elif self.bonus_visible:
            self.bonus_age+=1
            if self.bonus_age>=600:self.bonus_visible=False;self.bonus_collect=0
            elif s.player==(0x71,0x80) and not self.bonus_collect:self.bonus_collect=0x46
        if self.bonus_collect:
            self.bonus_collect-=1
            if self.bonus_collect==0x44:
                self.bonus_visible=False;s.sound_event(19);s.control.score+=self.bonus_points;s.set_score(s.control.score)
        # $0949 waits for pop, crush, score overlays and harpoon poses to clear.
        if s.monsters.actors and not any(m.active for m in s.monsters.actors) and not any(r.state in ('wobble','fall','shatter') for r in s.rock_logic.actors) and s.pump.popping is None and not s.pump.active and s.pump.target is None and self.bonus_collect<=2:
            s.sound.stop_all();s.sound_event(8)
            self.clear_timer=(s.sound.duration(8)+1)//2
            s.pump.clear();self.bonus_visible=False

    def sprites(self):
        if self.bonus_visible:yield self.bonus_code,self.bonus_color,0x71,0x80,0
        if 2<self.bonus_collect<=0x44:
            yield self.bonus_score_code,0,0x69,0x80,0
            yield 0x64,0,0x79,0x80,0
