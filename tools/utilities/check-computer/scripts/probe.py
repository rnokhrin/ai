"""Non-privileged local inventory. Run with Python 3 from the intended workspace."""
import json, os, platform, shutil, subprocess, sys
from pathlib import Path

def read(*cmd):
    if not shutil.which(cmd[0]):
        return None
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=12, text=True, errors="replace", check=False)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None

def gib(value):
    return round(int(value) / 2**30, 2) if value and str(value).strip().isdigit() else None

def inspect():
    system = platform.system()
    ans = dict(os=system, version=platform.release(), arch=platform.machine(),
               python=platform.python_version(), bits=64 if sys.maxsize>2**32 else 32,
               free_GiB=gib(shutil.disk_usage(Path.cwd()).free),
               tools={x:bool(shutil.which(x)) for x in
                      ("ffmpeg","ffprobe","uv","python3","py","git","conda","deep-filter","nvidia-smi")},
               in_venv=sys.prefix!=sys.base_prefix)
    if system=="Darwin":
        ans.update(cpu=read("sysctl","-n","machdep.cpu.brand_string"),
                   arm64=read("sysctl","-n","hw.optional.arm64"),
                   rosetta=read("sysctl","-n","sysctl.proc_translated"),
                   ram_GiB=gib(read("sysctl","-n","hw.memsize")),
                   macOS=platform.mac_ver()[0])
    elif system=="Linux":
        ans["wsl"]="microsoft" in platform.release().lower()
        for filename,key in [("/proc/meminfo","MemTotal"),("/proc/cpuinfo","model name")]:
            try:
                line=next(l for l in Path(filename).read_text().splitlines() if l.startswith(key))
                x=line.split(":",1)[1].strip()
                if key=="MemTotal": ans["ram_GiB"]=gib(int(x.split()[0])*1024)
                else: ans["cpu"]=x
            except (OSError,StopIteration,ValueError,IndexError): pass
        ans["display"]=read("lspci","-mm") or ""
        ans["display"]=[l for l in ans["display"].splitlines() if "VGA" in l or "3D controller" in l]
        try: ans["container_limit_GiB"]=gib(Path("/sys/fs/cgroup/memory.max").read_text())
        except OSError: pass
    elif system=="Windows":
        def ps(command):
            return read("powershell.exe","-NoProfile","-NonInteractive","-Command",command)
        ans.update(cpu=ps("(Get-CimInstance Win32_Processor).Name"),
                   ram_GiB=gib(ps("(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory")),
                   display=ps("(Get-CimInstance Win32_VideoController).Name"))
    ans["nvidia"]=read("nvidia-smi","--query-gpu=name,driver_version,memory.total,memory.free",
                       "--format=csv,noheader")
    return ans
if __name__=="__main__":
    print(json.dumps(inspect(),ensure_ascii=False,indent=2))
