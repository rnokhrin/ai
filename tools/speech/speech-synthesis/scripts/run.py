"""Локальная озвучка. Текст передаётся по stdin, вне истории команд."""
import sys, json, os
from pathlib import Path

def main():
    modeldir=Path("models/OmniVoice").resolve()
    def present():
        sizes={"model.safetensors":2450344112,"audio_tokenizer/model.safetensors":805665628}
        return (all((modeldir/f).is_file() and (modeldir/f).stat().st_size==n for f,n in sizes.items())
                and all((modeldir/f).is_file() for f in ("config.json","audio_tokenizer/config.json","tokenizer.json")))
    if sys.argv[1:]==["--prepare"]:
        if present(): print("Модель озвучки на месте"); return
        from huggingface_hub import snapshot_download
        snapshot_download("k2-fsa/OmniVoice",local_dir=str(modeldir),ignore_patterns=["*.md","*.wav","*.mp3","*.png","*.jpg","*.html"])
        if not present(): raise ValueError("Проверьте версию и файлы OmniVoice")
        return
    out=Path(sys.argv[1])
    cfg=json.load(sys.stdin)
    text=cfg['text'].strip()
    if not text: raise ValueError("Пустой текст")
    import torch, soundfile as sf
    from omnivoice import OmniVoice
    device=os.environ.get("SPEECH_DEVICE") or ("cuda:0" if torch.cuda.is_available() else "cpu")
    model=OmniVoice.from_pretrained(str(modeldir),device_map=device,
        dtype=torch.float32 if device=="cpu" else torch.float16)
    opts={"text":text,"language":"ru"}
    filename="voice.wav"
    if cfg.get("ref"):
        if not cfg.get("permission") or not cfg.get("ref_text","").strip():
            raise ValueError("Нужны разрешение и точная расшифровка образца")
        opts.update(ref_audio=cfg["ref"],ref_text=cfg["ref_text"])
        filename="my-voice.wav"
    elif cfg.get("style"): opts.update(instruct=cfg["style"])
    audio=model.generate(**opts)
    result=out/filename
    if result.exists(): raise FileExistsError(filename)
    sf.write(str(result),audio[0],model.sampling_rate)
    if sf.info(str(result)).frames<=0: raise ValueError("Пустой результат")

if __name__=="__main__": main()
