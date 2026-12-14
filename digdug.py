"""Dig Dug native Python translation. No Z80 interpreter.
Standalone decoded assets and native data tables; see README.
Graphics decode and routine references: Suspence00/digdug-decomp (MIT).
"""
from __future__ import annotations
import argparse, struct, zlib, time
from functools import lru_cache
from player import Player
from enemy import Enemies
from pump import Pump
from life import Life
from rocks import Rocks
from progression import Progression
from bonus import BonusLife
from sound import SoundEngine, PygameAudio, RATE
from pathlib import Path
import json
import game_data as data

W,H=224,288
FPS=60.6060606

def address(row,col):
    if row<2: return 0x3dd+32*row-col
    if row>=34: return 0x1d+32*(row-34)-col
    return (29-col)*32+row-2

def layout_index(round_no):
    return round_no-1 if round_no<16 else 11+(round_no&3)

def decode_position(b): return ((b<<4)&255)+1,b&240

def stamp(v,p,vertical,long):
    # CPU0 $1928: two columns/rows of original foreground mask characters.
    if vertical:
        n=8 if long else 4
        v[p:p+n+2]=bytes([0]+[2]*n+[4])
        v[p+32:p+32+n+2]=bytes([1]+[3]*n+[5])
    else:
        n=6 if long else 4
        for i in range(n+2):
            k=p+32*i
            v[k:k+2]=bytes((10,11) if i==0 else (6,7) if i==n+1 else (8,9))

class Assets:
    """Decoded graphics and named tables; no external ROM archive."""
    def __init__(self):
        root=Path(__file__).with_name('assets')
        def read(name,size):
            data=(root/name).read_bytes()
            if len(data)!=size:raise ValueError(f'{name}: unexpected size {len(data)}')
            return data
        def pixels(name,count,size):
            data=read(name,count*size)
            return [data[i:i+size] for i in range(0,len(data),size)]
        self.chars=pixels('characters.bin',128,64)
        self.bg=pixels('backgrounds.bin',256,64)
        self.sprites=pixels('sprites.bin',256,256)
        self.maps=read('tilemaps.bin',4096)
        palette=json.loads((root/'palette.json').read_text(encoding='utf-8'))
        self.pal=tuple(tuple(c) for c in palette['rgb'])
        self.sc=tuple(palette['sprite_clut']);self.bc=tuple(palette['background_clut'])

class Scene:
    def __init__(self,a,round_no=1,bank=0,difficulty=1,invincible=False,lives=3,bonus_dip=24):
        self.a=a; self.difficulty=difficulty; self.round=round_no; self.map=bank; self.colorbank=((round_no-1)%12)//4*16
        self.v=bytearray([0x7f])*1024
        # $17AE: HL points at $83C0 at loop exit.
        for k in range(0x40,0x3c0): self.v[k]=0x8d if k%32==1 else 0x7e if k%32<3 else 0x7f
        self.v[0x41]=0x8f; self.v[0x3c0]=0x8e; self.v[0x3a1]=0x8f
        self.v[:64]=bytes([0x0c])*64
        idx=layout_index(round_no)
        # $18AC: eight pointers, first four vertical, last four horizontal.
        for i in range(8):
            p=data.TUNNELS[idx][i]
            if p: stamp(self.v,p-0x8000,i<4,idx==0)
        stamp(self.v,0x1d0,False,False)
        # Save original uncut field for the first-life entrance ($18AC).
        self.uncut_shaft=(bytes(self.v[0x202:0x211]),bytes(self.v[0x222:0x231]))
        # Preview shows center-entry shaft, as used on later entries ($190A/$1919).
        self.v[0x202:0x211]=bytes(data.SHAFT_LEFT)
        self.v[0x222:0x231]=bytes(data.SHAFT_RIGHT)
        self.rocks=[decode_position(b) for b in data.ROCK_LAYOUTS[idx] if b]
        self.enemies=[(i,*decode_position(b)) for i,b in enumerate(data.ENEMY_LAYOUTS[idx]) if b]
        # $19C5 round HUD; $1845 spare lives mask, two spare lives selected.
        for i,b in enumerate(data.ROUND_LABEL): self.v[8-i]=b
        self.v[0x23]=0x10+round_no%10; self.v[0x24]=0x10+(round_no//10)%10 if round_no>=10 else 0x7f
        for k in (0x1d,0x1b):
            for q in (k,k-1,k+31,k+32): self.v[q]=0x7f
        # High score header $1432 and leading-zero suppressed player score.
        for i,b in enumerate(data.HIGH_LABEL): self.v[0x3d4-i]=b
        # Initial standalone scene HUD; Cabinet overlays the live scores.
        for i,b in enumerate(data.P1_LABEL): self.v[0x3da-i]=b
        for i,b in enumerate((0x8c,0x8c,0x8c,0x8c,0x10,0x10)): self.v[0x3fc-i]=b
        for i,b in enumerate((0x8c,0x11,0x10,0x10,0x10,0x10)): self.v[0x3f2-i]=b
        self.player=(0x71,0x80)
        self.player_sprite=6; self.player_flip=0
        self.control=Player(self)
        self.monsters=Enemies(self,difficulty)
        self.pump=Pump(self)
        self.life=Life(self,invincible)
        self.start_lives=lives;self.bonus_dip=bonus_dip;self.bonus_life=BonusLife(lives,bonus_dip)
        self.life.spares=lives-1;self.life.draw_lives()
        self.rock_logic=Rocks(self,data.ROCK_LAYOUTS[idx])
        self.escape_mode=False;self.speed_phase=0;self.is_demo=False;self.progress=Progression(self)
        self.sound=SoundEngine()

    def sound_event(self,track,restart=False):
        self.sound.request(track,restart)

    def tick(self,direction=None,pump_held=False,freeze=False,pump_pressed=None):
        if not self.life.over and not self.life.dying:
            self.check_bonus_life()
        if self.progress.clear_timer:
            self.progress.clear_timer-=1
            if not self.progress.clear_timer:self.advance_round()
            return
        if self.rock_logic.crushed_player is not None or (self.life.dying and any(r.state in ('wobble','fall','shatter') for r in self.rock_logic.actors)):
            self.rock_logic.update();return
        if self.life.tick():return
        if self.is_demo:
            # CPU0 $09E6: rocks/monsters ($1F00), harpoon ($0DA2),
            # collision ($134E). CPU1 movement follows in this native
            # demo scheduler; not a claim about exact inter-CPU IRQ phase.
            self.rock_logic.update()
            if not self.life.dying:
                self.monsters.update(freeze)
                if not self.life.dying:
                    move=self.pump.update(pump_held,direction,pump_pressed)
                    self.life.collision()
                    if not self.life.dying:
                        if move and not self.pump.active:self.control.update(direction)
                        if not freeze:self.progress.update()
            return
        # CPU1 $01C0: extension flag skips movement in normal play too.
        if self.pump.update(pump_held,direction,pump_pressed) and not self.pump.active:
            self.control.update(direction)
        self.rock_logic.update()
        if not self.life.dying:
            self.monsters.update(freeze)
            self.life.collision()
            if not self.life.dying and not freeze:self.progress.update()

    def advance_round(self):
        score,spares=self.control.score,self.life.spares
        bonus=self.bonus_life
        if self.round==255:
            # Round 256 is intentionally not modeled.
            self.life.over=True;return
        Scene.tile.cache_clear()
        self.__init__(self.a,self.round+1,self.map,self.difficulty,self.life.invincible,self.start_lives,self.bonus_dip)
        self.bonus_life=bonus
        self.control.score=score;self.set_score(score);self.life.spares=spares;self.life.ready=0x78
        self.life.draw_lives()

    def check_bonus_life(self):
        if self.bonus_life.check(self.control.score):
            self.life.spares+=1;self.life.draw_lives();self.sound_event(7)
            return True
        return False

    def set_score(self,score):
        digits=f"{score%1000000:06d}"
        digits=digits[:-2].lstrip("0").rjust(4," ")+digits[-2:]
        for i,d in enumerate(digits): self.v[0x3fc-i]=0x8c if d==" " else 0x10+int(d)

    @lru_cache(maxsize=8192)
    def tile(self,bg,fg,group):
        a=self.a; fc=((fg>>4)&14)|((fg>>3)&2)
        return b"".join(bytes(a.pal[fc if f else a.bc[group*4+b]]) for b,f in zip(a.bg[bg],a.chars[fg&127]))

    def render(self):
        a=self.a; pix=bytearray(W*H*3)
        for row in range(36):
            for col in range(28):
                k=address(row,col); bg=a.maps[self.map*1024+k]; fg=self.v[k]
                group=(self.colorbank+(bg>>4))&63
                tile=self.tile(bg,fg,group)
                for y in range(8):
                    p=((row*8+y)*W+col*8)*3
                    pix[p:p+24]=tile[y*24:y*24+24]
        def sprite(code,color,x,y,flip=0):
            # Native gameplay coordinates converted to the upright tile grid.
            x-=17; y+=16
            for j in range(16):
                for i in range(16):
                    if not(0<=x+i<W and 16<=y+j<H-16):continue
                    pen=a.sprites[code][(15-j if flip&1 else j)*16+(15-i if flip&2 else i)]; c=a.sc[color*4+pen]
                    if c==31:continue  # CLUT index 15 is transparent; opaque black is valid.
                    p=((y+j)*W+x+i)*3; pix[p:p+3]=bytes(a.pal[c])
        # CPU0 $1B2E: sprite $9800/$9801 = $38/$06 (black excavation mask).
        # CPU1 $02B1: BIT 4,(HL) at $8401; JR NZ,$02C6 clears mask XY.
        # Only draw the excavation mask during dirt contact, not tunnel walking.
        if not self.life.hidden and not self.control.walking and self.rock_logic.crushed_player is None:sprite(0x38,6,*self.player)
        for args in self.rock_logic.sprites():sprite(*args)
        for args in self.progress.sprites():sprite(*args)
        for code,color,x,y,flip in self.pump.sprites():sprite(code,color,x,y,flip)
        for m in self.monsters.actors:
            if not m.active or not m.visible:continue
            if m.inflation>=2:
                raw=(0x83 if m.fygar else 0x80)+m.inflation-2
                code=(raw&0xc0)|((raw&0x3f)<<2)
                x,y=m.x-8,m.y-(4 if m.inflation==2 else 8)
                codes=[[code+2,code],[code+3,code+1]]
                if m.flip&2:codes=[r[::-1] for r in codes]
                if m.flip&1:codes=codes[::-1]
                for j,row in enumerate(codes):
                    for i,c in enumerate(row):sprite(c,2 if m.fygar else 1,x+16*i,y+16*j,m.flip)
            elif m.inflation==1:sprite(0x27 if m.fygar else 0x23,2 if m.fygar else 1,m.x,m.y,m.flip)
            else:sprite(m.code,m.color,m.x,m.y,m.flip)
            for args in self.monsters.fire_sprites(m):sprite(*args)
        if self.pump.popping is not None and not self.pump.popping.visible and self.pump.score_sprites:
            c,x,y=self.pump.score_sprites;sprite(c,10,x,y);sprite(0x47,10,x+16,y)
        overlay,pose=self.pump.player_pose()
        flip=(1 if self.pump.direction==4 else 2 if self.pump.direction==6 else 0) if pose is not None else self.player_flip
        if overlay is not None:sprite(overlay,7,*self.player,flip)
        if not self.life.hidden:sprite(self.player_sprite if pose is None else pose,0,*self.player,flip)
        # CPU1 $0351: flower HUD uses nine units sprites and three tens sprites.
        if getattr(self,"show_flowers",True):
            units=min(self.round%10,9) if self.round<70 else 8
            for i,c in enumerate(data.FLOWER_UNITS[units:units+9]):
                if c!=0x32:sprite(c,0x19,0x61+16*i,8)
            tens=min(self.round//10,6)
            t=data.FLOWER_TENS[tens]
            for x,c in zip(t[:3],t[3:]):
                if x and c!=0x32:sprite(c,0x18,x,0)
        for args in self.life.words():sprite(*args)
        return bytes(pix)

def png(path, rgb, *, exclusive=False):
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    scan=b''.join(b'\0'+rgb[y*W*3:(y+1)*W*3] for y in range(H))
    with Path(path).open('xb' if exclusive else 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(scan))+chunk(b'IEND',b''))

def screenshot(round_no, rgb, directory=Path('.')):
    # Continue after existing captures, including across resets and runs.
    directory=Path(directory); prefix=f'digdug_round_{round_no:03}_'
    previous=[int(p.stem[len(prefix):]) for p in directory.glob(prefix+'*.png') if p.stem[len(prefix):].isdigit()]
    number=max(previous,default=0)+1
    while True:
        path=directory/f'{prefix}{number:04}.png'
        try:
            png(path,rgb,exclusive=True)
            return path
        except FileExistsError:
            number+=1

def main():
    from service import ServiceMenu, load_settings
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--round',type=int,default=1,choices=range(1,256),metavar='1..255');p.add_argument('--map',type=int,choices=range(4),default=0);p.add_argument('--scale',type=int,choices=range(1,7),default=3);p.add_argument('--png',type=Path);p.add_argument('--frames',type=int,default=0);p.add_argument("--test-move",choices=("up","down","left","right"));p.add_argument('--difficulty',type=int,choices=range(4),default=1);p.add_argument('--freeze-enemies',action='store_true');p.add_argument('--invincible',action='store_true');p.add_argument('--lives',type=int,choices=(1,2,3,5),default=3);p.add_argument('--bonus-dip',type=int,choices=range(0,57,8),default=24,help='DSWA bonus-life bits (decimal); see README');p.add_argument('--mute',action='store_true');p.add_argument('--direct',action='store_true',help='skip attract and start a one-player test game');p.add_argument('--demo-sequence',type=int,choices=(1,2),help='start directly in original attract gameplay sequence 1 or 2');p.add_argument('--no-continue',dest='allow_continue',action='store_false',help='disable the original Allow Continue DIP');p.add_argument('--allow-continue',dest='allow_continue',action='store_true',help='enable the Allow Continue DIP');p.add_argument('--audio-test',action='store_true',help='play three original sound cues and report the mixer format');p.add_argument('--scores-file',type=Path,default=Path(__file__).with_name('digdug_scores.json'));p.add_argument('--settings-file',type=Path,default=Path(__file__).with_name('digdug_settings.json'));p.add_argument('--bezel',action='store_true',help='start with cabinet artwork');p.add_argument('--fullscreen',action='store_true');pre,_=p.parse_known_args();p.set_defaults(**load_settings(pre.settings_file));o=p.parse_args()
    if o.direct and o.demo_sequence:p.error("--direct and --demo-sequence are mutually exclusive")
    try:a=Assets()
    except (OSError,KeyError,ValueError) as e:p.exit(1,f'Asset error: {e}\nKeep the assets folder beside digdug.py.\n')
    scene=Scene(a,o.round,o.map,o.difficulty,o.invincible,o.lives,o.bonus_dip)
    if o.test_move:
        for _ in range(o.frames or 120):scene.control.update({"up":0,"right":2,"down":4,"left":6}[o.test_move])
        print(f"position={scene.player} score={scene.control.score} steps={scene.control.steps}")
    rgb=scene.render()
    if o.png:png(o.png,rgb);return
    if o.test_move:return
    import pygame
    if not o.mute:pygame.mixer.pre_init(RATE,-16,2,512,allowedchanges=0)
    pygame.init()
    try:
        audio=PygameAudio(pygame,enabled=not o.mute)
        if o.audio_test:
            audio.test(scene.sound);pygame.quit();return
    except RuntimeError as e:
        pygame.quit();p.exit(1,f'Audio error: {e}\n')
    from cabinet import Cabinet
    cabinet=Cabinet(Scene,a,o)
    from display import Display
    display=Display(pygame,o.scale,o.bezel,o.fullscreen);paused=False;service=None;frames=0
    rgb=cabinet.render();running=True;deadline=time.perf_counter()
    keys={pygame.K_UP:0,pygame.K_RIGHT:2,pygame.K_DOWN:4,pygame.K_LEFT:6};held=[]
    while running:
        for e in pygame.event.get():
            if e.type==pygame.QUIT:running=False
            if e.type==pygame.KEYDOWN:
                if e.key==pygame.K_F10:display.toggle_bezel();continue
                if e.key==pygame.K_F11:display.toggle_fullscreen();continue
                if service is not None:
                    if e.key in (pygame.K_ESCAPE,pygame.K_F2):service=None;held.clear();audio.reset()
                    elif e.key==pygame.K_UP:service.move(-1)
                    elif e.key==pygame.K_DOWN:service.move(1)
                    elif e.key==pygame.K_LEFT:service.change(-1)
                    elif e.key==pygame.K_RIGHT:service.change(1)
                    elif e.key in (pygame.K_RETURN,pygame.K_KP_ENTER):
                        action=service.confirm()
                        if action=='cancel':service=None;held.clear();audio.reset()
                        elif action=='apply':
                            try:service.apply(o)
                            except OSError:service.error=True
                            else:
                                cabinet=Cabinet(Scene,a,o);service=None;paused=False;held.clear();audio.reset()
                    continue
                if e.key==pygame.K_F2:service=ServiceMenu(o);audio.reset();held.clear()
                elif e.key==pygame.K_ESCAPE:running=False
                elif e.key==pygame.K_F3:cabinet=Cabinet(Scene,a,o);audio.reset();paused=False
                elif e.key==pygame.K_5:cabinet.coin()
                elif e.key in (pygame.K_1,pygame.K_2):
                    pressed=pygame.key.get_pressed()
                    if cabinet.start(1 if e.key==pygame.K_1 else 2,pump=pressed[pygame.K_SPACE] or pressed[pygame.K_LCTRL] or pressed[pygame.K_z]):audio.reset();held.clear()
                elif e.key in keys:
                    if e.key in held:held.remove(e.key)
                    held.append(e.key)
                elif e.key in (pygame.K_PAGEUP,pygame.K_PAGEDOWN) and cabinet.mode=='game':
                    old=cabinet.scene;new=cabinet.new_scene((old.round-1+(1 if e.key==pygame.K_PAGEUP else -1))%255+1);cabinet.players[cabinet.active]=new;cabinet.activate(cabinet.active);audio.reset()
                elif e.key==pygame.K_TAB and cabinet.mode=='game':cabinet.scene.map=(cabinet.scene.map+1)%4
                elif e.key==pygame.K_F5:paused=not paused;audio.reset()
                elif e.key==pygame.K_F12:screenshot(cabinet.scene.round,rgb)
            elif e.type==pygame.KEYUP and e.key in held:held.remove(e.key)
            elif e.type==pygame.WINDOWFOCUSLOST:held.clear()
        if not paused and service is None:
            direction=keys[held[-1]] if held else None;pressed=pygame.key.get_pressed()
            pump_held=pressed[pygame.K_SPACE] or pressed[pygame.K_LCTRL] or pressed[pygame.K_z]
            pcm=cabinet.update(direction,pump_held)
            if not o.mute:audio.push(pcm)
            rgb=cabinet.render()
        if service is not None:rgb=service.render(a)
        elif paused:rgb=cabinet.render()
        pygame.display.set_caption(f'Dig Dug | {cabinet.mode} | round {cabinet.scene.round} | credits {cabinet.credits}')
        display.draw(rgb);deadline+=1/FPS;delay=deadline-time.perf_counter();time.sleep(delay) if delay>0 else None
        if delay<-.1:deadline=time.perf_counter()
        if not paused and service is None:frames+=1
        if o.frames and frames>=o.frames:running=False
    pygame.quit()
if __name__=='__main__':main()
