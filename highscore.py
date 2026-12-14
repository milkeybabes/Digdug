"""BEST 5 / initials. CPU0 $32F0-$3574, $35E7-$371A; CPU1 factory EAROM $1EDE.
The original EAROM is represented by a local JSON file (not emulated hardware).
"""
import json
from pathlib import Path
from dataclasses import dataclass
import game_data as data

# $33F8: skips tile $34; valid $1A..$33, $35..$37.
CODES=tuple(range(0x1a,0x34))+(0x35,0x36,0x37)

def name_text(codes):
    return ''.join(chr(65+x-0x1a) if 0x1a<=x<=0x33 else {0x35:'.',0x36:'-',0x37:' '}.get(x,' ') for x in codes)

@dataclass
class Record:
    score:int
    round:int
    initials:list

class Scores:
    def __init__(self,a,path=None):
        self.path=Path(path) if path else None
        raw=bytes(data.FACTORY_SCORES)
        self.rows=[Record(int(raw[3*i:3*i+3].hex()),raw[32+i],list(raw[16+3*i:19+3*i])) for i in range(4,-1,-1)]
        if self.path and self.path.exists():
            try:
                saved=json.loads(self.path.read_text(encoding='utf-8'))
                rows=[Record(x['score'],x['round'],x['initials']) for x in saved['best5']]
                if len(rows)!=5 or any(type(r.score)!=int or not 0<=r.score<=999999 or type(r.round)!=int or not 1<=r.round<=255 or len(r.initials)!=3 or any(type(c)!=int or c not in CODES for c in r.initials) for r in rows) or any(rows[i].score<rows[i+1].score for i in range(4)):raise ValueError('invalid table')
                self.rows=rows
            except (OSError,ValueError,TypeError,KeyError) as e:print(f'High scores ignored: {e}')
    def rank(self,score):
        # Strict comparison: existing equal scores retain priority.
        return next((i for i,r in enumerate(self.rows) if score>r.score),None)
    def insert(self,score,round_no):
        rank=self.rank(score)
        if rank is None:return None
        self.rows.insert(rank,Record(score,round_no,[0x37]*3));self.rows.pop();return rank
    def save(self):
        if not self.path:return
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            temp=self.path.with_suffix(self.path.suffix+'.tmp')
            temp.write_text(json.dumps({'best5':[{'score':r.score,'round':r.round,'initials':r.initials,'name':name_text(r.initials)} for r in self.rows]},indent=2)+'\n',encoding='utf-8');temp.replace(self.path)
        except OSError as e:print(f'Could not save high scores: {e}')

def descriptor(v,p):
    raw=data.SCORE_DESCRIPTORS[p]
    color,n,lo,hi=raw[:4];k=(hi<<8|lo)-0x8000
    for b in raw[4:]:
        ch=chr(b)
        base=ord(ch)-48 if ch.isdigit() else ord(ch)-65+10 if 'A'<=ch<='Z' else {' ':0x27,'.':0x25,'!':0x24,'-':0x26}.get(ch)
        if base is not None:v[k]=base+color;k-=32
    return p+n+4

def digits(v,k,score,highlight=0):
    for i,ch in enumerate(str(score).rjust(6)):
        v[k-32*i]=(0x37 if ch==' ' else 0x10+int(ch))|highlight

def two_digits(v,k,n,highlight=0):
    # 2-digit decimal field, suppress leading zero ($3664).
    for i,ch in enumerate(str(n%100).rjust(2)):
        v[k-32*i]=(0x37 if ch==' ' else 0x10+int(ch))|highlight

def table(v,rows,selected=None):
    descriptor(v,0x3763)
    for i,r in enumerate(rows):
        k=0x35d-2*(4-i);flag=0x40 if i==selected else 0
        for j,ch in enumerate(data.RANK_LABELS[i]):v[k-j*32]=ch|flag
        digits(v,k-5*32,r.score,flag);two_digits(v,k-15*32,r.round,flag)
        for j,ch in enumerate(r.initials):v[k-(19+j)*32]=ch|flag

def entry_screen(v,rows,rank,initials,index,age):
    p=0x372d
    for _ in range(3):p=descriptor(v,p)
    r=rows[rank];digits(v,0x32f,r.score);two_digits(v,0x32f-11*32,r.round)
    for i,ch in enumerate(initials):v[0x12f-32*i]=ch^(0x80 if i==index and age&16 else 0)
    table(v,rows,rank)

def congratulations(v,score,age):
    p=0x3777
    for _ in range(4):p=descriptor(v,p)
    if age&16:return
    for i,ch in enumerate(str(score).rjust(6)):
        if ch==' ':continue
        glyph=data.LARGE_DIGITS[int(ch)]
        for x in range(4):
            for y in range(4):v[0x36d-32*(4*i+x)+y]=glyph[x*4+y]
