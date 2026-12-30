"""CPU, без регистрации. Две модели из открытого примера sherpa-onnx."""
import sys, json, tarfile, wave, shutil, tempfile
from pathlib import Path
from urllib.request import urlopen

folder=Path("models/diar")
base="https://github.com/k2-fsa/sherpa-onnx/releases/download/"
sources={"segment.onnx":"speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2",
         "embed.onnx":"speaker-recongition-models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx"}

def install():
    folder.mkdir(parents=True,exist_ok=True)
    for name,url in sources.items():
        dest=folder/name
        if dest.exists():
            if dest.stat().st_size=={"segment.onnx":5992913,"embed.onnx":39593762}[name]: continue
            raise ValueError("Размер модели отличается от проверенного. Сверьте источник и переместите повреждённую копию отдельно.")
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            path=Path(temp)/name
            with urlopen(base+url,timeout=120) as stream, path.open("xb") as file:
                shutil.copyfileobj(stream,file)
            if url.endswith(".bz2"):
                with tarfile.open(path,"r:bz2") as arc:
                    entry=next(m for m in arc if m.isfile() and m.name.lstrip("./")=="sherpa-onnx-pyannote-segmentation-3-0/model.onnx")
                    with arc.extractfile(entry) as data, (Path(temp)/"model").open("xb") as f:
                        shutil.copyfileobj(data,f)
                path=Path(temp)/"model"
            if path.stat().st_size!={"segment.onnx":5992913,"embed.onnx":39593762}[name]: raise ValueError("Размер модели отличается от проверенного. Сверьте источник.")
            path.replace(dest)

def engine(n):
    import sherpa_onnx as sh
    seg=sh.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(folder/"segment.onnx"))
    cfg=sh.OfflineSpeakerDiarizationConfig(
        segmentation=sh.OfflineSpeakerSegmentationModelConfig(pyannote=seg),
        embedding=sh.SpeakerEmbeddingExtractorConfig(model=str(folder/"embed.onnx")),
        clustering=sh.FastClusteringConfig(num_clusters=n,threshold=0.5),
        min_duration_on=0.3,min_duration_off=0.5)
    if not cfg.validate(): raise ValueError("Проверьте оба файла ONNX")
    return sh.OfflineSpeakerDiarization(cfg)

def by_pauses(rows,signal,count):
    """Только для поочерёдной речи с паузами и известным числом участников."""
    import numpy as np
    import sherpa_onnx as sh
    if count<2: raise ValueError("Для повторной группировки укажите число участников")
    blocks=[]
    for r in rows:
        a,b=r['start'],r['end']
        if blocks and a<blocks[-1][1]-0.05: raise ValueError("Есть пересечение голосов. Отключите режим пауз.")
        if blocks and a-blocks[-1][1]<0.4:
            blocks[-1][1]=max(blocks[-1][1],b)
        else:
            blocks.append([a,b])
    if len(blocks)<count or any(b-a<0.7 for a,b in blocks):
        raise ValueError("Недостаточно раздельных реплик. Отключите режим пауз.")
    extractor=sh.SpeakerEmbeddingExtractor(sh.SpeakerEmbeddingExtractorConfig(model=str(folder/"embed.onnx")))
    vectors=[]
    for a,b in blocks:
        stream=extractor.create_stream()
        stream.accept_waveform(16000,signal[int(a*16000):int(b*16000)])
        stream.input_finished()
        if not extractor.is_ready(stream): raise ValueError("Слишком короткий фрагмент для сравнения голосов")
        vectors.append(extractor.compute(stream))
    labels=sh.FastClustering(sh.FastClusteringConfig(num_clusters=count,threshold=0.5))(np.asarray(vectors,np.float32))
    return [dict(start=a,end=b,speaker="Спикер "+str(int(i)+1),method="pauses") for (a,b),i in zip(blocks,labels)]

def main():
    import numpy as np
    if sys.argv[1:]==["--prepare"]:
        install()
        print("Частота модели:",engine(-1).sample_rate)
        return
    src,out=map(Path,sys.argv[1:3])
    count=int(sys.argv[3]) if len(sys.argv)>3 else -1
    with wave.open(str(src)) as f:
        if (f.getframerate(),f.getsampwidth(),f.getnchannels())!=(16000,2,1):
            raise ValueError("Нужен WAV PCM16, моно 16 кГц")
        signal=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(np.float32)/32768
    sd=engine(count)
    if sd.sample_rate!=16000: raise ValueError("Частота модели отличается от 16 кГц")
    rows=[dict(start=max(0,float(r.start)),end=min(float(r.end),len(signal)/16000),
               speaker="Спикер "+str(r.speaker+1)) for r in sd.process(signal).sort_by_start_time()]
    rows=[r for r in rows if r["end"]>r["start"]]
    if not rows: raise ValueError("Нет интервалов речи")
    if "--pauses" in sys.argv:
        rows=by_pauses(rows,signal,count)
        print("Группировка по голосам целых реплик. Проверьте разделение по паузам на слух.")
    with (out/"intervals.json").open("x",encoding="utf-8") as f:
        json.dump(rows,f,ensure_ascii=False,indent=2)
    found=len({r["speaker"] for r in rows})
    print("Найдено голосов:",found)
    if count>0 and found!=count: raise ValueError("Число голосов расходится. Проверьте интервалы вручную.")

if __name__=="__main__": main()
