"""Set up a private Windows Python runtime and verified model files in this folder."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import time
import urllib.request
import urllib.parse
import zipfile

ROOT = Path(__file__).resolve().parent
APP = ROOT / "LinguaVideo"
ENV = APP / "runtime"
PYTHON = ENV / "Scripts/python.exe"
CACHE = ROOT / ".downloads"
TOOLS = APP / "tools"
FFMPEG = {
    "url": "https://github.com/GyanD/codexffmpeg/releases/download/8.1.2/ffmpeg-8.1.2-essentials_build.zip",
    "size": 109728040,
    "sha256": "db580001caa24ac104c8cb856cd113a87b0a443f7bdf47d8c12b1d740584a2ec",
}


def read_lock(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def matches(path, item):
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == item["sha256"]


def download(item, target):
    """Resume interrupted HTTPS transfers, verify the digest before making the file usable."""
    if matches(target, item):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    size = item["size"]
    if part.is_file() and part.stat().st_size >= size:
        if matches(part, item):
            part.replace(target)
            return target
        part.unlink()
    print(f"下载 {target.name}  ({size/1e6:.1f} MB)", flush=True)
    stalls = 0
    checkpoint = 0
    while True:
        offset = part.stat().st_size if part.is_file() else 0
        if offset >= size:
            break
        previous = offset
        headers = {"User-Agent": "Shengdu-Installer/1.0", "Accept-Encoding": "identity"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        url = item.get("fallback",item["url"]) if stalls >= 2 else item["url"]
        req = urllib.request.Request(url, headers=headers)
        failure = None
        try:
            with urllib.request.urlopen(req, timeout=55) as remote:
                if remote.status == 206 and not remote.headers.get("Content-Range","").startswith(f"bytes {offset}-"):
                    raise RuntimeError(f"{target.name} 的续传范围不正确，请稍后重试。")
                if remote.status == 200:
                    offset = 0
                if remote.status not in (200, 206):
                    raise OSError(f"HTTP {remote.status}")
                written = offset
                with part.open("ab" if offset else "wb") as file:
                    while True:
                        buf = remote.read(64*1024)
                        if not buf:
                            break
                        written += len(buf)
                        if written > size:
                            raise RuntimeError(f"{target.name} 大小异常。")
                        file.write(buf)
                        if written >= checkpoint + 64*1024**2:
                            checkpoint = written
                            print(f"{target.name}  {100 * written / size:.1f}%",flush=True)
        except (OSError, http.client.HTTPException) as exc:
            failure = str(exc)[:120]
        cur = part.stat().st_size if part.is_file() else 0
        stalls = stalls+1 if cur <= previous else 0
        if stalls >= 6:
            raise RuntimeError(f"下载中断，请检查网络后重新运行安装。{target.name} {failure or ''}")
        if stalls:
            time.sleep(min(2**stalls, 10))
    if not matches(part, item):
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{target.name} 校验失败，已拒绝使用。请重新运行安装。")
    part.replace(target)
    return target


def install_packages(cuda):
    if not PYTHON.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    specs = [x for x in read_lock("windows-wheels.json")
             if cuda or not x["name"].startswith("nvidia-")]
    def fetch(spec):
        name = Path(urllib.parse.unquote(urllib.parse.urlsplit(spec["url"]).path)).name
        return download(spec, CACHE / "wheels" / name)
    with ThreadPoolExecutor(5) as pool:
        wheels = list(pool.map(fetch, specs))
    subprocess.run([str(PYTHON), "-m", "pip", "--disable-pip-version-check", "install",
                    "--no-index", "--no-deps", *map(str,wheels)], check=True)
    subprocess.run([str(PYTHON), "-m", "pip", "check"], check=True)


def media_tools():
    TOOLS.mkdir(exist_ok=True)
    bins = ("ffmpeg.exe","ffprobe.exe")
    search_path = str(TOOLS) + os.pathsep + os.environ.get("PATH","")
    if not all(shutil.which(b,path=search_path) for b in bins):
        archive = download(FFMPEG, CACHE / "ffmpeg-8.1.2.zip")
        with zipfile.ZipFile(archive) as z:
            for exe in bins:
                entry = next(key for key in z.namelist() if key.endswith("/bin/"+exe))
                temp = TOOLS / (exe+".part")
                with z.open(entry) as src, temp.open("wb") as dst:
                    shutil.copyfileobj(src,dst)
                temp.replace(TOOLS / exe)
    exe = shutil.which("ffmpeg.exe",path=search_path)
    filters = subprocess.check_output([exe,"-hide_banner","-filters"])
    encoders = subprocess.check_output([exe,"-hide_banner","-encoders"])
    if b" ass " not in filters or b"libx264" not in encoders or b"libmp3lame" not in encoders:
        raise RuntimeError("请将包含 libass、libx264、libmp3lame 的 FFmpeg 完整版和 ffprobe 放入 LinguaVideo/tools。")


def install_models(local=None):
    def fetch(spec):
        path = APP / "models" / spec["path"]
        if local and not path.exists():
            source = local / spec["path"]
            if matches(source,spec):
                path.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source,path)
                return
        download(spec,path)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch,read_lock("models.json")))


def main():
    parser=argparse.ArgumentParser(description="安装声渡的本地处理环境")
    parser.add_argument("--cpu",action="store_true",help="不下载 NVIDIA 运行库")
    parser.add_argument("--models-from",type=Path,help="复用已有声渡 models 文件夹，校验通过后复制到本版本")
    args=parser.parse_args()
    if sys.version_info[:2]!=(3,12) or sysconfig.get_platform()!="win-amd64":
        raise RuntimeError("请先安装 Windows x64 版 Python 3.12，再运行 install.cmd。")
    print("[1/4] 准备独立的 Python 环境",flush=True)
    install_packages(not args.cpu and bool(shutil.which("nvidia-smi")))
    print("[2/4] 检查 FFmpeg",flush=True)
    media_tools()
    print("[3/4] 获取识别、分离和英语配音模型",flush=True)
    install_models(args.models_from)
    print("[4/4] 合并音色文件并生成本机试听",flush=True)
    subprocess.run([str(PYTHON), "-X","utf8", "prepare.py"],cwd=APP,check=True)
    print("安装完成。双击 start.cmd 打开声渡。",flush=True)


if __name__=="__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("安装未完成。", exc, file=sys.stderr)
        sys.exit(1)
