"""Check aligned, 16-bit mono PCM WAV tracks. The agent must also check them by ear."""
import argparse, array, json, math, sys, wave

def compare(left,right):
    with wave.open(str(left),"rb") as a, wave.open(str(right),"rb") as b:
        for x in (a,b):
            if x.getnchannels()!=1 or x.getsampwidth()!=2 or x.getcomptype()!="NONE":
                raise ValueError("Use mono WAV PCM16 copies for this check.")
        if (a.getnframes(),a.getframerate())!=(b.getnframes(),b.getframerate()):
            raise ValueError("Tracks do not share a time base.")
        rate=a.getframerate()
        energy=[0,0]; solo=[0,0]; dot=0; peaks=[0,0]; frames=0
        while True:
            x,y=[array.array("h",w.readframes(max(1,rate//10))) for w in (a,b)]
            if not x and not y: break
            if len(x)!=len(y): raise ValueError("Truncated input")
            if sys.byteorder=="big": x.byteswap(); y.byteswap()
            frames+=len(x)
            ex,ey=[sum(i*i for i in v) for v in (x,y)]
            dot+=sum(i*j for i,j in zip(x,y))
            for k,(u,v,z) in enumerate(((ex,ey,x),(ey,ex,y))):
                energy[k]+=u
                peaks[k]=max(peaks[k],max(map(abs,z)))
                if u>4*v and u>len(z)*100**2: solo[k]+=len(z)
        if not frames or frames!=a.getnframes() or min(energy)==0: raise ValueError("Empty, muted or truncated track")
        corr=dot/math.sqrt(energy[0]*energy[1])
        return dict(seconds=round(frames/rate,3),peak=peaks,
                    dominant_seconds=[round(n/rate,3) for n in solo],
                    correlation=round(corr,4),review=abs(corr)>.98 or min(solo)<.1*rate)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("left");p.add_argument("right")
    args=p.parse_args()
    try:
        result=compare(args.left,args.right)
    except (ValueError, wave.Error, EOFError, OSError) as exc:
        p.error(f"{exc}. Supply two aligned mono WAV PCM16 files.")
    print(json.dumps(result,indent=2))
    sys.exit(2 if result["review"] else 0)
