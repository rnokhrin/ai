"""Смонтировать два голоса по проверенным интервалам или поправить смену дорожки."""
import json,sys,array,math,wave,subprocess
from pathlib import Path

def read(path):
    with wave.open(str(path)) as f:
        if (f.getsampwidth(),f.getnchannels(),f.getframerate())!=(2,1,16000):
            raise ValueError("Нужен PCM16, моно 16 кГц")
        x=array.array("h",f.readframes(f.getnframes()))
    if sys.byteorder=="big": x.byteswap()
    return x

def main(folder,manual):
    audio=read(folder/"input.wav")
    if manual:
        tracks=[read(folder/f"speaker-{j}.wav") for j in (1,2)]
        if any(len(x)!=len(audio) for x in tracks): raise ValueError("Длина дорожек отличается от исходника")
        # Действие 1 или 2 переносит исходный звук, swap меняет местами выходы модели.
        cuts=json.loads((folder/"edits.json").read_text(encoding="utf-8-sig"))
    else:
        turns=json.loads((folder/"intervals.json").read_text(encoding="utf-8"))
        labels=sorted(set(t["speaker"] for t in turns))
        if len(labels)!=2: raise ValueError("Для монтажа нужны два говорящих")
        cuts=[[t["start"],t["end"],labels.index(t["speaker"])+1] for t in turns]
        tracks=[array.array("h",[0])*len(audio) for _ in range(2)]
    last=0
    for start,end,mode in cuts:
        lo,hi=round(start*16000),round(end*16000)
        if not (last<=lo<hi<=len(audio)) or mode not in (1,2,"swap"):
            raise ValueError("Проверьте границы и порядок интервалов. Для наложений используйте модель.")
        last=hi
        for i in range(lo,hi):
            w=min(1.,(i-lo)/160,(hi-1-i)/160)
            a,b=tracks[0][i],tracks[1][i]
            x,y=(b,a) if mode=="swap" else ((audio[i],0) if mode==1 else (0,audio[i]))
            tracks[0][i]=round(a*(1-w)+x*w)
            tracks[1][i]=round(b*(1-w)+y*w)
    dest=folder/"edit" if manual else folder
    if manual: dest.mkdir(exist_ok=False)
    for i,x in enumerate(tracks,1):
        if sys.byteorder=="big": x.byteswap()
        with (dest/f"speaker-{i}.wav").open("xb") as file, wave.open(file,"wb") as w:
            w.setparams((1,2,16000,0,"NONE","not compressed"))
            w.writeframes(x.tobytes())
    print("Монтаж по времени. Сравните дорожки с оригиналом и проверьте границы.")
    subprocess.run([sys.executable,str(Path(__file__).with_name("check_tracks.py")),
        str(dest/"speaker-1.wav"),str(dest/"speaker-2.wav")],check=True)
if __name__=="__main__": main(Path(sys.argv[1]),"--manual" in sys.argv)
