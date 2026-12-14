"""Native F2 cabinet configuration, not an emulation of hardware diagnostics.
DIP choices: MAME digdug.cpp (Namco Rev 2), CPU0 $3A85, bonus.py.
"""
import json
from pathlib import Path
from bonus import NORMAL, FIVE

# Preserve the verified native baseline; MAME's configured Easy is bank zero.
DEFAULTS = dict(lives=3, difficulty=1, bonus_dip=24, allow_continue=True)
MAME_DEFAULTS = dict(DEFAULTS, difficulty=0)
CHOICES = dict(lives=(1,2,3,5), difficulty=(0,1,2,3),
               bonus_dip=(0,8,16,24,32,40,48,56), allow_continue=(False,True))
DIFFICULTIES = ('EASY','MEDIUM','HARD','HARDEST')


def load_settings(path):
    result = DEFAULTS.copy()
    try:
        raw = json.loads(Path(path).read_text(encoding='utf-8'))
        if isinstance(raw, dict):
            for key, choices in CHOICES.items():
                v = raw.get(key)
                if type(v) is type(DEFAULTS[key]) and v in choices:
                    result[key] = v
    except (OSError, ValueError, TypeError):
        pass
    return result


def save_settings(path, values):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = {k:values[k] for k in CHOICES}
    for k,v in clean.items():
        if type(v) is not type(DEFAULTS[k]) or v not in CHOICES[k]:
            raise ValueError('Invalid setting: '+k)
    tmp=path.with_name(path.name+'.tmp')
    tmp.write_text(json.dumps(clean, indent=2)+'\n', encoding='utf-8')
    tmp.replace(path)


def bonus_label(lives,dip):
    first,second,interval=(FIVE if lives==5 else NORMAL)[dip]
    if not first:return 'NONE'
    k=lambda n: str(n//1000)+'K'
    return k(first)+((' '+k(second)) if second else '')+((' EVERY '+k(interval)) if interval else ' ONLY')


class ServiceMenu:
    fields=tuple(CHOICES)
    rows=7
    def __init__(self,options):
        self.values={k:getattr(options,k) for k in self.fields}
        self.selected=0
        self.error=False
    def move(self,delta):self.selected=(self.selected+delta)%self.rows
    def change(self,delta):
        if self.selected>=len(self.fields):return
        k=self.fields[self.selected]; choices=CHOICES[k]
        self.values[k]=choices[(choices.index(self.values[k])+delta)%len(choices)]
    def confirm(self):
        if self.selected==4:
            self.values=MAME_DEFAULTS.copy();return 'stay'
        if self.selected==5:return 'apply'
        if self.selected==6:return 'cancel'
        if self.selected<4:self.change(1)
        return 'stay'
    def apply(self,options):
        save_settings(options.settings_file,self.values)
        for k,v in self.values.items():setattr(options,k,v)
    def render(self,a):
        from digdug import W,H
        pix=bytearray(W*H*3)
        white=(255,255,255);yellow=(255,223,0);cyan=(0,215,255);gray=(160,160,160)
        def line(row,text,color=white,col=1):
            for i,c in enumerate(text[:28-col]):
                if c==' ':continue
                glyph=ord(c)-ord('A')+0x1a if 'A'<=c<='Z' else ord(c)-ord('0')+0x10 if '0'<=c<='9' else 0x35 if c=='.' else 0x36 if c=='-' else 0x37
                for y in range(8):
                    for x in range(8):
                        if a.chars[glyph][y*8+x]:
                            p=((row*8+y)*W+(col+i)*8+x)*3;pix[p:p+3]=bytes(color)
        line(2,'DIG DUG SERVICE',yellow,6)
        line(4,'CABINET SETTINGS',cyan,6)
        entries=[('LIVES',str(self.values['lives'])),('DIFFICULTY',DIFFICULTIES[self.values['difficulty']]),('BONUS LIFE',bonus_label(self.values['lives'],self.values['bonus_dip'])),('ALLOW CONTINUE','YES' if self.values['allow_continue'] else 'NO'),('MAME DEFAULTS',''),('SAVE AND RESET',''),('CANCEL','')]
        for i,(label,value) in enumerate(entries):
            row=7+i*3; color=yellow if i==self.selected else white
            if i==self.selected:
                for y in range(7):
                    for x in range(1+min(y,6-y)):
                        q=((row*8+y)*W+3+x)*3;pix[q:q+3]=bytes(yellow)
            line(row,label,color,2)
            if value:line(row+1,value,cyan if i==self.selected else gray,3)
        line(29,'UP DOWN SELECT',gray,2);line(30,'LEFT RIGHT CHANGE',gray,2)
        line(31,'ENTER CONFIRM',gray,2);line(32,'F2 ESC CANCEL',gray,2)
        if self.error:line(34,'SETTINGS SAVE FAILED',yellow,2)
        else:line(34,'SAVE RESTARTS GAME',gray,2)
        return bytes(pix)
