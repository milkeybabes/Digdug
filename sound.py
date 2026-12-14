"""Native CPU2 sound sequencer ($00B6, $034E, $0391, $04D5) and Namco WSG.
Based on original dd1.7 tables and MIT Suspence00/digdug-decomp translation.
No Z80 interpreter or recorded samples. Two audio updates per video frame.
"""
from array import array
import game_data as data

RATE=48000
SAMPLES=396  # 48000 / (2 * 60.6060606)
PRIORITY=(1,8,2,3,20,7,4,5)

class SoundEngine:
    def __init__(self):
        self.waves=data.SOUND_WAVES
        self.tempo=list(data.SOUND_TEMPOS); self.tracks={};self.pending=set();self.phase=[0]*3
        self.voices=[(0,0,0)]*3;self.idle=80

    def descriptor(self,i):return data.SOUND_DESCRIPTORS[i]
    def duration(self,i):
        start,count,_=self.descriptor(i);times=[]
        for j in range(start,start+count):
            stream=data.SOUND_SEQUENCES[j];ticks=1
            for off in range(0,256,2):
                if stream[off]==255:break
                ticks+=(self.tempo[i]*stream[off+1])&255 or 256
            else:raise ValueError('unterminated sound track')
            times.append(ticks)
        return min(times)

    def request(self,i,restart=False):
        if restart:self.tracks.pop(i,None)
        self.pending.add(i)

    def stop_all(self):
        self.pending.clear();self.tracks.clear();self.idle=80

    def active(self,i):return i in self.pending or i in self.tracks

    def play(self,i):
        start,count,ch=self.descriptor(i)
        self.pending.discard(i)
        state=self.tracks.setdefault(i,[[0,0] for _ in range(count)])
        done=False
        for k in range(count):
            j=start+k;pos,tick=state[k];tick=(tick+1)&255
            stream=data.SOUND_SEQUENCES[j];note=stream[pos]
            if note==255:self.voices[ch+k]=(0,0,0);done=True;continue
            table=data.SOUND_FREQUENCIES[min(data.SOUND_PITCH_BANKS[j],2)]
            freq=table[note>>4]>>(note&15)
            decay=data.SOUND_DECAY[j]
            if note==0xc0:vol=0
            elif j==5 and tick<6:vol=tick*2
            elif j not in (4,5) and tick<6:vol=(~tick)&15
            else:vol=10 if not decay or tick<decay else max(0,10-(tick-decay))
            self.voices[ch+k]=(freq<<4,data.SOUND_WAVE_IDS[j]&7,vol&15)
            if tick==((self.tempo[i]*stream[pos+1])&255):pos=(pos+2)&255;tick=0
            state[k]=[pos,tick]
        if done:
            self.tracks.pop(i,None)
            # CPU2 $040D completion callbacks clear conflicting effects.
            clears=({4,5,8,7,9} if i in (4,5,8,7,9) else set())
            if clears:
                for k in range(10,19):self.tracks.pop(k,None);self.pending.discard(k)
            if i in (5,8):self.tempo[17]=16
            elif i==6:self.tempo[17]=10
            elif i==9:self.tempo[17]=12

    def tick(self,moving=False,gameplay=True):
        self.voices=[(0,0,0)]*3
        high=next((i for i in PRIORITY if self.active(i)),None)
        if high is not None:self.play(high)
        else:
            if moving:
                self.play(17);self.idle=80
            else:
                self.idle=max(1,self.idle-1)
                if self.idle==1 and gameplay:self.play(18)
            for group in ((15,16),(10,11,12,13),(14,),(9,6),(19,)):
                i=next((i for i in group if self.active(i)),None)
                if i is not None:self.play(i)
        if self.active(0):self.play(0)
        return self.voices

    def pcm(self):
        # Original 96 kHz WSG accumulator, decimated by two to 48 kHz PCM.
        result=array('h');p=self.phase;waves=self.waves;voices=self.voices
        for _ in range(SAMPLES):
            mix=0
            for c,(freq,wave,vol) in enumerate(voices):
                if freq:
                    p[c]=(p[c]+freq*2)&0xfffff
                    mix+=waves[wave][p[c]>>15]*vol
            result.append(max(-32767,min(32767,mix*65)))
        return result.tobytes()

    def frame(self,moving=False,gameplay=True):
        out=bytearray()
        for _ in range(2):self.tick(moving,gameplay);out.extend(self.pcm())
        return bytes(out)

class PygameAudio:
    """SDL mixer output. Never silently reject a negotiated channel layout."""
    def __init__(self,pygame,enabled=True):
        self.pygame=pygame;self.channel=None;self.buffer=bytearray();self.channels=0
        if not enabled:return
        mixer=pygame.mixer
        errors=[]
        # SDL can convert this fixed application format to the actual device.
        # Stereo is the most broadly supported output on Windows.
        for channels in (2,1):
            try:
                if mixer.get_init()!=(RATE,-16,channels):
                    mixer.quit()
                    mixer.init(frequency=RATE,size=-16,channels=channels,buffer=512,allowedchanges=0)
                actual=mixer.get_init()
                if actual not in ((RATE,-16,1),(RATE,-16,2)):
                    raise RuntimeError(f'unexpected mixer format {actual!r}')
                self.channels=actual[2]
                self.channel=mixer.Channel(0)
                self.channel.set_volume(1.0)
                print(f'Audio: {actual[0]} Hz, signed 16-bit, {self.channels} channel(s) - enabled',flush=True)
                return
            except (pygame.error,RuntimeError) as e:
                errors.append(str(e));self.channel=None
        raise RuntimeError('Unable to initialise audio: '+'; '.join(errors)+' (use --mute to run without sound)')

    def sound(self,pcm):
        if self.channels==2:
            mono=array('h');mono.frombytes(pcm)
            stereo=array('h',[0])*(len(mono)*2)
            stereo[0::2]=mono;stereo[1::2]=mono
            pcm=stereo.tobytes()
        return self.pygame.mixer.Sound(buffer=pcm)

    def push(self,pcm):
        if self.channel is None:return
        self.buffer.extend(pcm)
        # Two video frames per chunk; SDL queues the next chunk automatically.
        if len(self.buffer)<SAMPLES*8:return
        sound=self.sound(bytes(self.buffer));self.buffer.clear()
        if not self.channel.get_busy():self.channel.play(sound)
        elif self.channel.get_queue() is None:self.channel.queue(sound)

    def test(self,engine):
        if self.channel is None:raise RuntimeError('Audio test requires sound to be enabled')
        for track,label in ((1,'Opening tune'),(15,'Harpoon'),(8,'Round clear')):
            engine.stop_all();engine.request(track)
            pcm=b''.join(engine.frame(False,False) for _ in range((engine.duration(track)+1)//2))
            samples=array('h');samples.frombytes(pcm)
            print(f'{label}: PCM peak {max(map(abs,samples))}, playing...',flush=True)
            snd=self.sound(pcm);self.channel.play(snd)
            while self.channel.get_busy():self.pygame.time.wait(10)
            self.pygame.time.wait(250)
        engine.stop_all()
        print('Audio test complete.',flush=True)

    def reset(self):
        self.buffer.clear()
        if self.channel is not None:self.channel.stop()
