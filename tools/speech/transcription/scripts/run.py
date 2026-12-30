"""Локальная расшифровка. Рабочая папка содержит models/."""
import sys, json, time
from pathlib import Path
from faster_whisper import WhisperModel

def stamp(t):
    mins, ms = divmod(max(0, round(t*1000)), 60000)
    h, m = divmod(mins,60)
    return f"{h:02}:{m:02}:{ms//1000:02},{ms%1000:03}"

def main():
    args=sys.argv[1:]
    init=args==["--prepare"]
    name=Path("models/whisper/name.txt")
    size=name.read_text().strip() if name.is_file() else "small"
    if size not in ("tiny","base","small","medium","large-v3"):
        raise ValueError("Укажите многоязычную модель tiny, base, small, medium или large-v3")
    model=WhisperModel(size,device="cpu",compute_type="int8",
                      download_root=str(name.parent),local_files_only=not init)
    if init:
        print("Модель доступна:", size)
        return
    src,out=map(Path,args)
    start=time.monotonic()
    segments,info=model.transcribe(str(src),language="ru",word_timestamps=True,
                                   vad_filter=False,beam_size=5)
    cues=[]; pieces=[]; words=[]
    for seg in segments:
        t=seg.text.strip()
        if not t or seg.end<=seg.start: continue
        cues.append(f"{len(cues)+1}\n{stamp(seg.start)} --> {stamp(seg.end)}\n{t}\n\n")
        pieces.append(t)
        for w in seg.words or []:
            if w.start is not None and w.end is not None and w.end>w.start and w.word.strip():
                words.append(dict(start=w.start,end=w.end,text=w.word))
    if not cues:
        raise ValueError("Речь не распознана. Проверьте дорожку и язык.")
    for key,value in [("captions.srt","".join(cues)),("text.txt"," ".join(pieces)+"\n"),
                      ("words.json",json.dumps(words,ensure_ascii=False,indent=2))]:
        with (out/key).open("x",encoding="utf-8") as f: f.write(value)
    print(f"Длина {info.duration:.2f} с, обработка {time.monotonic()-start:.2f} с. Границы слов приблизительны.")

if __name__=="__main__": main()
