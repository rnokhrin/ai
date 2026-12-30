"""Подготовить или применить MossFormer2 к локальной записи."""
import sys, os, shutil, subprocess
from pathlib import Path

def main():
    name="MossFormer2_SS_16K"
    root=Path("models").resolve()
    ckpt=root/"checkpoints"/name
    def present():
        pointer=ckpt/"last_best_checkpoint"; data=ckpt/"last_best_checkpoint.pt"
        return (pointer.is_file() and pointer.read_text().strip()==data.name and
                data.is_file() and data.stat().st_size==670353271)
    if sys.argv[1:]==["--prepare"]:
        if present(): print("Модель разделения на месте"); return
        from huggingface_hub import snapshot_download
        snapshot_download("alibabasglab/"+name,local_dir=str(ckpt))
        if not present(): raise ValueError("Проверьте размер и версию весов MossFormer2")
        return
    src,out=[Path(x).resolve() for x in sys.argv[1:]]
    if not present(): raise ValueError("Сначала подготовьте модель")
    os.chdir(root)
    sys.argv=sys.argv[:1]
    from clearvoice import ClearVoice
    task=ClearVoice(task="speech_separation",model_names=[name])
    result=task(input_path=str(src),online_write=False)
    os.chdir(out)
    task.write(result,output_path="./pair.wav")
    files=sorted(out.rglob("*_s*.wav"))
    if len(files)!=2: raise ValueError("Ожидались две дорожки. Проверьте файлы pair в папке результата.")
    for i,f in enumerate(files,1):
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",str(f),"-ar","16000","-ac","1",
                       "-c:a","pcm_s16le",str(out/f"speaker-{i}.wav")],check=True)
    test=Path(__file__).with_name("check_tracks.py")
    ret=subprocess.run([sys.executable,str(test),str(out/"speaker-1.wav"),str(out/"speaker-2.wav")])
    if ret.returncode: raise ValueError("Дорожки требуют дополнительной проверки. Сравните с исходником.")
    print("Сравните обе дорожки на слух, включая места одновременной речи.")
if __name__=="__main__": main()
