"""CPU0 $0C51/$0C81/$0D60/$0D6C/$0D84: bonus life state.
DIP schedules match MAME 0.289 digdug (Namco Rev 2), DSWA bits 3..5.
"""
# (first, second, interval); zero means no further awards.
NORMAL = {0:(0,0,0), 8:(20000,70000,70000), 16:(10000,50000,50000),
          24:(20000,60000,0), 32:(10000,40000,40000), 40:(10000,40000,0),
          48:(20000,60000,60000), 56:(10000,0,0)}
FIVE = {0:(0,0,0), 8:(20000,60000,0), 16:(30000,80000,80000),
        24:(20000,0,0), 32:(20000,60000,60000), 40:(30000,70000,0),
        48:(20000,50000,0), 56:(30000,0,0)}

class BonusLife:
    def __init__(self, lives=3, dip=24):
        self.first,self.second,self.interval=(FIVE if lives==5 else NORMAL)[dip]
        self.next=self.first
        self.awards=0

    def check(self,score):
        # Original 6-digit BCD comparator skips awards while MSB >= $90.
        score%=1000000
        if not self.next or score>=900000 or score<self.next:return False
        self.awards+=1
        self.next=self.second if self.awards==1 else (self.next+self.interval if self.interval else 0)
        return True
