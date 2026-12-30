"""Меню «Речь». Запуск из состава библиотеки, без сети при обработке."""
import os, sys, shutil, subprocess, json, wave, tempfile, argparse
from datetime import datetime
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec

HERE=Path(__file__).resolve().parent
AI=HERE.parents[3]
WORK=AI.parent
KEYS={"noise":("noise-reduction","Убрать шум"),"asr":("transcription","Расшифровать"),
      "diar":("diarization","Разметить участников"),"split":("voice-separation","Разделить два голоса"),
      "tts":("speech-synthesis","Озвучить текст"),"meeting":("","Расшифровать с участниками"),
      "turns":("","Монтаж по паузам, только два голоса без перебиваний")}
CHOICES=list(KEYS)
WIN=os.name=="nt"
EXE=".exe" if WIN else ""
def worker(key): return AI/"tools"/"speech"/KEYS[key][0]/"scripts"
def interpreter(key): return WORK/"env"/key/("Scripts/python.exe" if WIN else "bin/python")
def model_files(key):
    d=WORK/"models"
    if key=="asr":
        q=d/"whisper"/"name.txt"
        size=q.read_text().strip() if q.exists() else "small"
        return list((d/"whisper").glob("models--*--faster-whisper-"+size+"/snapshots/*/model.bin")) or [d/"missing"]
    if key=="diar": return [d/"diar"/x for x in ("segment.onnx","embed.onnx")]
    if key=="split": return [d/"checkpoints"/"MossFormer2_SS_16K"/x for x in ("last_best_checkpoint","last_best_checkpoint.pt")]
    if key=="tts": return [d/"OmniVoice"/x for x in ("model.safetensors","audio_tokenizer/model.safetensors","config.json","audio_tokenizer/config.json","tokenizer.json")]
    return []
def packages(key):
    modules={"asr":["faster_whisper","ctranslate2"],"diar":["sherpa_onnx","numpy"],
             "split":["clearvoice","torch","huggingface_hub"],"tts":["omnivoice","torch","soundfile"]}
    p=WORK/"env"/key
    dirs=[p/"Lib/site-packages"] if WIN else list(p.glob("lib/python*/site-packages"))
    return any(all((folder/mod).is_dir() or (folder/(mod+".py")).is_file() for mod in modules[key]) for folder in dirs)

def needs(key):
    if key=="turns": return needs("diar")
    if key=="meeting": return sorted(set(needs("asr")+needs("diar")))
    items=[x for x in ("ffmpeg","ffprobe") if not shutil.which(x)]
    if key=="noise":
        if not shutil.which("deep-filter"): items.append("deep-filter")
    else:
        if not interpreter(key).is_file() or not packages(key): items.append("окружение "+key)
        if not all(x.is_file() and x.stat().st_size>0 for x in model_files(key)): items.append("модель "+key)
        elif key=="diar" and [x.stat().st_size for x in model_files(key)]!=[5992913,39593762]:
            items.append("проверить размеры моделей diar")
        elif key=="split" and model_files(key)[1].stat().st_size!=670353271:
            items.append("проверить веса split")
        elif key=="tts" and [f.stat().st_size for f in model_files(key)[:2]]!=[2450344112,805665628]:
            items.append("проверить веса tts")
    return items
def report():
    print("Оценка по файлам. Работоспособность проверяется отдельно.")
    for i,k in enumerate(CHOICES,1):
        need=needs(k)
        print(f"{i}. {KEYS[k][1]} [{k}] — "+("нужно: "+", ".join(need) if need else "доступен пробный запуск"))

def setup(key):
    if key=="turns": return setup("diar")
    if key=="meeting":
        failures=[]
        for part in ("asr","diar"):
            try: setup(part)
            except (subprocess.CalledProcessError,ValueError,OSError) as exc:
                print(part,exc); failures.append(part)
        if failures: raise ValueError("Проверьте: "+", ".join(failures))
        return
    if key=="noise":
        if needs(key): raise ValueError("Проверьте bin/deep-filter и FFmpeg по карточке очистки")
        subprocess.run(["deep-filter","--version"],check=True)
        return
    resource=worker(key)
    env=WORK/"env"/key
    if (env/".speech-env").exists() and (env/"packages.txt").is_file() and packages(key) and interpreter(key).is_file():
        print("Используем существующее окружение",key)
    elif not interpreter(key).exists() or (env/".speech-env").is_file():
        subprocess.run([sys.executable,str(AI/"tools/utilities/python-environment/scripts/prepare.py"),
                        str(env),str(resource/"requirements.txt")],check=True)
    else:
        raise ValueError("В env уже есть чужое окружение. Проверьте его и оставьте без изменений.")
    subprocess.run([str(interpreter(key)),str(resource/"run.py"),"--prepare"],check=True)
    print("Скачивание завершено. Проверьте на примере:",key)

def make_wav(src,dest,rate):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-i",str(src),"-map","0:a:0","-vn","-ac","1",
                    "-ar",str(rate),"-c:a","pcm_s16le",str(dest)],check=True)
    with wave.open(str(dest)) as f:
        if f.getnframes()<1: raise ValueError("Пустая запись")
        return f.getnframes()/f.getframerate()

def get_file(name):
    p=Path(name.strip().strip('"').strip("'")).expanduser().resolve()
    if not p.is_file(): raise ValueError("Файл не найден. Укажите полный путь к записи.")
    return p

def run(key,src,out,n=-1,voice=None,pauses=False):
    if needs(key): raise ValueError("Сначала подготовьте: "+", ".join(needs(key)))
    if key!="tts":
        audio=out/("original.wav" if key=="noise" else "input.wav")
        duration=make_wav(src,audio,48000 if key=="noise" else 16000)
        print(f"Длина записи {duration:.2f} с")
    parts=["asr","diar"] if key=="meeting" else (["diar"] if key=="turns" else [key])
    bad=[]
    for part in parts:
        py=sys.executable if part=="noise" else str(interpreter(part))
        cmd=[py,"-B",str(worker(part)/"run.py")]
        if part=="tts":
            cmd+=[str(out)]
            if voice.get('ref'):
                ref=out/'reference.wav'
                if not voice.get("permission"): raise ValueError("Нет согласия на использование голоса")
                if not 10<=make_wav(voice["ref"],ref,24000)<=20:
                    raise ValueError("Нужен образец 10–20 с")
                voice["ref"]=str(ref)
        else:
            cmd+=[str(audio),str(out)]
            if part=="noise": cmd+=[str(src)]
            if part=="diar": cmd+=[str(n)]+(["--pauses"] if pauses else [])
        process=subprocess.run(cmd,input=json.dumps(voice).encode("utf-8") if part=="tts" else None)
        if process.returncode:
            bad.append(part)
            print("Не пройдена проверка:",KEYS[part][1])
    if not bad and key=="turns":
        subprocess.run([sys.executable,"-B",str(worker("split")/"edit.py"),str(out)],check=True)
    if not bad and key=="meeting":
        spec=spec_from_file_location("speech_merge",HERE/"merge.py")
        module=module_from_spec(spec); spec.loader.exec_module(module)
        module.save(out)
    if bad: raise ValueError("Сохранены промежуточные файлы. Нужна проверка: "+", ".join(bad))
    if key=="split":
        print("Проверены только параметры WAV. Если слышны оба голоса вместе, попробуйте монтаж по паузам для поочерёдной речи.")
    print("Файлы готовы. Сверьте результат с контрольным примером.")

def main():
    os.chdir(WORK)
    os.environ["PATH"]=str(WORK/"bin")+os.pathsep+os.environ.get("PATH","")
    os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN="1",HF_HOME=str(WORK/"models"/"hf"),HF_HUB_DISABLE_TELEMETRY="1",DO_NOT_TRACK="1",
                      PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    parser=argparse.ArgumentParser(description="Речь. Без аргументов откроется меню.")
    parser.add_argument("action",nargs="?",choices=CHOICES+["status","setup"])
    parser.add_argument("file",nargs="?")
    parser.add_argument("--speakers",type=int)
    parser.add_argument("--out")
    parser.add_argument("--pauses",action="store_true",help="Поочерёдная речь с отчётливыми паузами, укажите --speakers")
    opt=parser.parse_args()
    key=opt.action
    if key=="status":
        report(); return
    if key=="setup":
        if opt.file not in KEYS: raise ValueError("Назовите функцию: "+", ".join(CHOICES))
        setup(opt.file); return
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    if not key:
        report()
        value=input("Номер действия или Enter для выхода: ").strip()
        if not value: return
        if value not in [str(i) for i in range(1,len(CHOICES)+1)]: raise ValueError("Нет такого номера")
        key=CHOICES[int(value)-1]
    if needs(key): raise ValueError("Сначала подготовьте: "+", ".join(needs(key)))
    n=opt.speakers or -1
    if not opt.action and key in ("diar","meeting"):
        n=int(input("Число говорящих, если известно. Enter — автоматически: ").strip() or -1)
    if opt.speakers==0 or (n!=-1 and n<1): raise ValueError("Укажите положительное число говорящих")
    if not opt.action and key in ("diar","meeting") and n>=2:
        opt.pauses=input("Повторить анализ по паузам для поочерёдных реплик? Enter — обычный, да — по паузам: ").strip().lower()=="да"
    if opt.pauses and (n<2 or key not in ("diar","meeting")): raise ValueError("Режим пауз требует diar или meeting и число участников")
    src=voice=None
    if key=="tts":
        voice={"text":input("Текст для озвучки: ").strip()}
        mode=input("Голос: Enter — обычный, 1 — женский, 2 — мужской, 3 — по образцу: ").strip()
        if mode not in ("","1","2","3"): raise ValueError("Нет такого варианта")
        if mode=="3":
            if input("Это ваш голос или есть разрешение владельца? Напишите да: ").strip().lower()!="да":
                print("Озвучка по образцу отменена."); return
            voice.update(permission=True,ref=get_file(input("Путь к образцу: ")),ref_text=input("Точный текст образца: ").strip())
        else: voice["style"]={"1":"female","2":"male"}.get(mode)
    else: src=get_file(opt.file or input("Путь к аудио или видео: "))
    folder=opt.out or (input("Папка результата, Enter — results: ").strip().strip('"').strip("'") if not opt.action else "")
    target=Path(folder or "results").expanduser().resolve()
    target.mkdir(exist_ok=True,parents=True)
    out=Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-")+key+"-",dir=target))
    print("Папка результата:",out,flush=True)
    if key=="turns": n=2; opt.pauses=True
    try: run(key,src,out,n,voice,opt.pauses)
    finally:
        if (out/"reference.wav").is_file(): (out/"reference.wav").unlink()
if __name__=="__main__":
    try: main()
    except (ValueError,OSError,EOFError,subprocess.CalledProcessError) as e:
        print("Остановлено.",e,file=sys.stderr); sys.exit(1)
    except KeyboardInterrupt:
        print("Отменено.",file=sys.stderr); sys.exit(130)
