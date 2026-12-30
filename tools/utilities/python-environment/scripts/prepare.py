"""Создать или дополнить только своё окружение. Запускается Python 3.11."""
from pathlib import Path
import sys, subprocess, shutil, os

def install(folder,requirements):
    if sys.version_info[:2]!=(3,11):
        raise SystemExit("Для этого набора запустите Python 3.11.")
    if not requirements.is_file(): raise SystemExit("Нет файла зависимостей")
    py=folder/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    marker=folder/".speech-env"
    if folder.is_symlink() or (folder.exists() and not marker.exists()):
        raise SystemExit("Папка уже занята. Не меняйте чужое окружение, выберите новую рабочую папку.")
    uv=shutil.which("uv")
    if not folder.exists():
        folder.mkdir(parents=True)
        marker.touch()
    if not py.exists():
        subprocess.run([sys.executable,"-m","venv",str(folder)],check=True)
    subprocess.run([str(py),"-c","import sys; assert sys.prefix != sys.base_prefix and sys.version_info[:2]==(3,11)"],check=True)
    prefix=[uv,"pip","install","--python",str(py)] if uv else [str(py),"-m","pip","install"]
    subprocess.run(prefix+["-r",str(requirements)],check=True)
    with (folder/"packages.txt").open("w",encoding="utf-8") as f:
        subprocess.run([str(py),"-m","pip","freeze"],stdout=f,check=True)
    print("Окружение подготовлено:",folder)
if __name__=="__main__":
    if len(sys.argv)!=3: raise SystemExit("prepare.py КАТАЛОГ requirements.txt")
    install(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
