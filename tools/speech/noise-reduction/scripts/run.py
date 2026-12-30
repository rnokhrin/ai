"""Обработать подготовленную копию WAV 48 кГц, не заменяя файлы."""
import os,subprocess,sys,shutil
from pathlib import Path

def main():
    src,out=map(Path,sys.argv[1:3])
    binary=Path("bin")/("deep-filter.exe" if os.name=="nt" else "deep-filter")
    exe=str(binary.resolve()) if binary.is_file() else shutil.which('deep-filter')
    if not exe: raise SystemExit("Нужен deep-filter. См. карточку «Убрать фоновый шум».")
    work=out/"processed"
    work.mkdir()
    subprocess.run([exe,"-D","-o",str(work),str(src)],check=True)
    files=list(work.glob("*.wav"))
    if len(files)!=1: raise ValueError("Проверьте содержимое processed")
    with files[0].open("rb") as source, (out/"clean.wav").open("xb") as target:
        shutil.copyfileobj(source,target)
    if len(sys.argv)>3:
        original=sys.argv[3]
        has_video=subprocess.check_output(["ffprobe","-v","error","-select_streams","V:0","-show_entries",
            "stream=index","-of","csv=p=0",original]).strip()
        if has_video:
            subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",original,"-i",str(out/"clean.wav"),
               "-map","0:V:0","-map","1:a:0","-c:v","copy","-c:a","aac",str(out/"clean.mkv")],check=True)
            print("Видео с первой видеодорожкой и очищенным звуком. Проверьте синхронность.")

if __name__=="__main__": main()
