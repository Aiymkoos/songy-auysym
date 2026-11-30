"""Original ambience and foley. The radio EQ is also applied to the bundled voice takes."""
import array
import math
import json
import random
import struct
import wave
from pathlib import Path

out=Path(__file__).resolve().parents[1]/"assets"
out.mkdir(exist_ok=True)
rng=random.Random(1717)
sr=22050
def sound(name,seconds,fn):
    arr=array.array("h")
    low=0
    for n in range(int(sr*seconds)):
        t=n/sr
        noise=rng.uniform(-1,1)
        low=.94*low+.06*noise
        value=fn(t,noise,low)
        edge=min(1,t*90,(seconds-t)*60)
        arr.append(int(32767*max(-.96,min(.96,value))*edge))
    with wave.open(str(out/(name+".wav")),"wb") as f:
        f.setparams((1,2,sr,0,"NONE","not compressed"));f.writeframes(arr.tobytes())
def sin(hz,t): return math.sin(2*math.pi*hz*t)
sound("plant",8,lambda t,n,l: .12*sin(50,t)+.065*sin(100,t)+.16*l*(1+.55*sin(.5,t))+.035*sin(74,t)*(.6+.4*sin(.25,t)))
sound("drain",8,lambda t,n,l:.14*sin(39,t)+.07*sin(40.5,t)+.35*l+.20*math.exp(-12*(t%2))*sin(570,t))
sound("step",.36,lambda t,n,l: (.86*l+.27*sin(72-55*t,t))*math.exp(-13*t)+.15*n*math.exp(-20*abs(t-.09)))
sound("contact",.25,lambda t,n,l: .34*n*math.exp(-36*t)+.23*sin(720,t)*math.exp(-18*t))
sound("static",1.05,lambda t,n,l:(.22*n+.32*l)*(.4+.6*abs(sin(9,t)))*math.exp(-1.4*t))
sound("bell",1.7,lambda t,n,l:(.25*sin(771,t)+.19*sin(1112,t)+.08*sin(1730,t))*math.exp(-2.4*(t%.72)))
sound("knocks",2.3,lambda t,n,l: (.62*sin(66,t)+.95*l)*math.exp(-20*(t%.72)))
sound("pursuit",4,lambda t,n,l:.21*sin(43,t)+(.39*sin(71,t)+.72*l)*math.exp(-10*(t%.5))+.16*l)
sound("dawn",4.4,lambda t,n,l:.12*(sin(196,t)+sin(246.94,t)+sin(293.66,t))*math.exp(-.5*t))
for path in out.glob("voice-*.wav"):
    with wave.open(str(path),"rb") as f:
        params=f.getparams()
        if params.sampwidth!=2 or params.nchannels!=1: continue
        raw=array.array("h",f.readframes(params.nframes))
    last=slow=0
    for i,a in enumerate(raw):
        slow += .078*(a-slow)
        last += .55*((a-slow)-last)
        raw[i]=int(19000*math.tanh(last/4300)+rng.uniform(-80,80))
    with wave.open(str(path),"wb") as f:
        f.setparams(params);f.writeframes(raw.tobytes())

# The audible third strike and splice share one timeline with the inspector.
with wave.open(str(out/"voice-echo.wav"),"rb") as echo:
    echo_rate=echo.getframerate()
    phrase=array.array("h",echo.readframes(echo.getnframes()))
strikes=(2.62,3.86,5.10)
speech_at=6.45
duration=speech_at+len(phrase)/echo_rate+.46
def tape_sample(t,n,l):
    value=.017*n+.018*sin(51,t)
    if t>.92:value+=.52*n*math.exp(-37*(t-.92))
    for i,onset in enumerate(strikes):
        if t>=onset:
            u=t-onset
            value+=(.54*sin(119,u)+.6*l)*math.exp(-16*u)
            value+=.29*sin(1201+i*194,u)*math.exp(-(13-2*i)*u)
    j=int((t-speech_at)*echo_rate)
    if 0<=j<len(phrase):value+=phrase[j]/36000
    return value
sound("original-reel",duration,tape_sample)
with wave.open(str(out/"original-reel.wav"),"rb") as source:
    pcm=array.array("h",source.readframes(source.getnframes()))
envelope=[]
for i in range(196):
    block=pcm[i*len(pcm)//196:(i+1)*len(pcm)//196]
    envelope.append(round(max(map(abs,block))/32768,4))
(out/"reel.json").write_text(json.dumps(dict(duration=duration,strikes=strikes,
    cut=[strikes[-1]+.12,speech_at-.02],voice=speech_at,envelope=envelope)),"utf-8")

