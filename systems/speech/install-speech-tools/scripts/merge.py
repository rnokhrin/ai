"""Совместить интервалы с отдельными словами. Не угадывать метки в паузах."""
import json, sys, math
from pathlib import Path

def clock(t):
    mins,ms=divmod(round(t*1000),60000)
    return f"{mins//60:02}:{mins%60:02}:{ms//1000:02},{ms%1000:03}"

def merge(words,turns):
    if not words or not turns: raise ValueError("Нужны слова с границами и интервалы говорящих")
    for item in words+turns:
        if not (0<=item["start"]<item["end"] and math.isfinite(item["end"])):
            raise ValueError("Недопустимый интервал")
    turns=sorted(turns,key=lambda s:s["start"])
    i=0; active=[]; rows=[]
    for w in sorted(words,key=lambda s:s["start"]):
        a,b=w["start"],w["end"]
        while i<len(turns) and turns[i]["start"]<b:
            active.append(turns[i]); i+=1
        active=[s for s in active if s["end"]>a]
        overlaps={}
        for s in active:
            duration=min(s['end'],b)-max(a,s['start'])
            if duration>0: overlaps[s["speaker"]]=max(duration,overlaps.get(s["speaker"],0))
        who="Проверить"
        if len(overlaps)==1 and max(overlaps.values()) >= (b-a)*0.5: who=next(iter(overlaps))
        value=w["text"].strip()
        if not value: continue
        if rows and rows[-1]["speaker"]==who and a-rows[-1]["end"]<1.2 and b-rows[-1]["start"]<6 and len(rows[-1]['text'])+len(value)<78:
            rows[-1]["text"]+=" "+value
            rows[-1]["end"]=max(b,rows[-1]["end"])
        else:
            rows.append(dict(start=a,end=b,speaker=who,text=value))
    if not rows: raise ValueError("Нет непустых слов")
    return rows

def save(folder):
    words,turns=[json.loads((folder/file).read_text(encoding="utf-8")) for file in ("words.json","intervals.json")]
    rows=merge(words,turns)
    with (folder/"speakers.md").open("x",encoding="utf-8") as md, (folder/"speakers.srt").open("x",encoding="utf-8") as sub:
        md.write("# Реплики по участникам\n\nВремя приблизительное. Сверьте места с пометкой «Проверить».\n\n")
        for i,row in enumerate(rows,1):
            t=clock(row["start"])+" --> "+clock(row["end"])
            label=row["speaker"]+": "+row["text"]
            md.write(f"- {t} **{row['speaker']}** — {row['text']}\n")
            sub.write(f"{i}\n{t}\n{label}\n\n")
    print("Отрывков для ручной проверки:",sum(r['speaker']=='Проверить' for r in rows))
if __name__=="__main__": save(Path(sys.argv[1]))
