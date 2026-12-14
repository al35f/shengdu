"""声渡 • local-only web server."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import RLock
from typing import Literal
import datetime, json, logging, re, shutil, time, uuid, os
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
import engine as eng
import original

ROOT=eng.ROOT
STATIC=ROOT/"static"
DATA=ROOT/"data"
DATA.mkdir(exist_ok=True)
MAX=2*1024**3
BUSY={"queued","working","canceling"}
lock=RLock()
jobs={}
worker=ThreadPoolExecutor(1)
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1"])
app.mount("/static",StaticFiles(directory=STATIC),name="static")
logging.basicConfig(filename=DATA/"server.log",encoding="utf-8",level=logging.INFO,format="%(asctime)s %(message)s")

class Options(BaseModel):
    voice:Literal['original','af_heart','am_michael','bf_emma','bm_george']=Field(
        default_factory=lambda: "original" if original.available() else "af_heart")
    sampleStart:float|None=Field(None,ge=0,allow_inf_nan=False)
    sampleLength:float=Field(6,ge=1,le=10,allow_inf_nan=False)
    music:bool=True
    subtitles:bool=True
    mask:bool=False
    position:int=Field(89,ge=4,le=96)
    height:int=Field(14,ge=8,le=40)

class Details(BaseModel):
    options:Options
    texts:list[str]|None=None

class Canceled(Exception):
    pass

def path(key):
    if not re.fullmatch("[a-f0-9]{32}",key): raise HTTPException(404,"任务不存在")
    return DATA/key

def get(key):
    if key not in jobs: raise HTTPException(404,"找不到这个任务，可能已被删除。")
    return jobs[key]

def save(j):
    file=path(j['id'])/"state.json"
    tmp=file.with_suffix(".tmp")
    tmp.write_text(json.dumps(j,ensure_ascii=False,indent=1),encoding="utf-8")
    tmp.replace(file)

def startup():
    for folder in DATA.iterdir():
        if not folder.is_dir() or not re.fullmatch("[a-f0-9]{32}",folder.name): continue
        try:
            if not (folder/"state.json").exists():
                if time.time()-folder.stat().st_mtime>86400:
                    shutil.rmtree(folder,ignore_errors=True)
                continue
            j=json.loads((folder/"state.json").read_text(encoding="utf-8"))
            j.pop("previewing",None)
            if j["id"]!=folder.name: continue
            if j["status"] in BUSY:
                j.update(status="failed",stage="处理已中断",error="服务曾关闭，请点击重试。")
                save(j)
            if j["status"]=="draft" and time.time()-j["created"]>86400:
                shutil.rmtree(folder,ignore_errors=True)
            else: jobs[j["id"]]=j
        except Exception: logging.exception("restore failed")
startup()

@app.middleware("http")
async def guard(request,call_next):
    if request.method not in ("GET","HEAD") and request.headers.get("X-Shengdu")!="1":
        return JSONResponse({"detail":"仅允许从本机工作台操作。"},status_code=403)
    if request.headers.get('sec-fetch-site')=='cross-site' and request.url.path!='/':
        return JSONResponse({"detail":"请从本机工作台打开。"},status_code=403)
    resp=await call_next(request)
    resp.headers["X-Content-Type-Options"]="nosniff"
    resp.headers["X-Frame-Options"]="DENY"
    resp.headers["Cache-Control"]="no-store" if request.url.path.startswith('/api') else "no-cache"
    return resp

@app.get("/")
def root():
    return FileResponse(STATIC/"index.html")

@app.get("/api/status")
def status():
    return {"app":"shengdu-local", "original":original.available(),
            "demo":(STATIC/"demo.mp4").is_file(),
            "ready":all((eng.MODELS/f).is_file() for f in ("voices.npz","kokoro.onnx","instrumental.onnx",
                    "whisper/model.bin","whisper/tokenizer.json","whisper/config.json","whisper/vocabulary.txt"))
                    and bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))}

@app.post("/api/stop")
def stop():
    with lock:
        if any(j["status"] in BUSY or j.get("previewing") for j in jobs.values()):
            raise HTTPException(409,"还有任务正在处理，请完成或取消任务后再关闭服务。")
        app.state.server.should_exit=True
        return {"ok":True}

@app.get("/api/jobs")
def history():
    with lock:
        return [{k:v for k,v in j.items() if k not in ("rows","pending")} for j in sorted(jobs.values(),key=lambda s:s["created"],reverse=True) if j["status"]!="draft"]

@app.get("/api/jobs/{key}")
def read(key:str):
    with lock:
        j=get(key)
        return {k:v for k,v in j.items() if k!="pending"}

@app.post("/api/upload")
async def upload(request:Request,name:str):
    if int(request.headers.get('content-length') or 0)>MAX: raise HTTPException(413,"视频不能大于 2 GB。")
    name=name.replace("\\","/").rsplit("/",1)[-1].strip()
    if Path(name).suffix.lower() not in {".mp4",".mov",".webm",".mkv",".avi",".m4v"}:
        raise HTTPException(400,"请选择 MP4、MOV、MKV、AVI、M4V 或 WebM 视频。")
    key=uuid.uuid4().hex
    folder=path(key)
    folder.mkdir()
    try:
        size=0
        with (folder/"input").open("wb") as f:
            async for chunk in request.stream():
                size+=len(chunk)
                if size>MAX: raise HTTPException(413,"视频不能大于 2 GB。")
                f.write(chunk)
        info=await run_in_threadpool(eng.inspect_video,folder)
        j=dict(id=key,name=name[:240],created=time.time(),size=size,info=info,status="draft",revision=0,rows=[],progress=0)
        save(j)
        with lock: jobs[key]=j
        return j
    except eng.MediaError as e:
        raise HTTPException(400,str(e))
    except (OSError,eng.subprocess.TimeoutExpired):
        logging.exception("upload")
        raise HTTPException(400,"读取失败，请检查磁盘空间和视频编码。")
    finally:
        if key not in jobs: shutil.rmtree(folder,ignore_errors=True)

@app.post("/api/jobs/{key}/preview")
def preview(key:str):
    with lock:
        j=get(key)
        folder=path(key)
        if (folder/"preview.mp4").is_file(): return {"ok":True}
        if j.get("previewing"): raise HTTPException(409,"正在准备预览。")
        j["previewing"]=True
    try:
        eng.run(eng.FF+eng.source("input")+["-map",f"0:{j['info']['stream']}","-map","0:a:0","-vf",
          "scale=w='min(iw,960)':h='min(ih,960)':force_original_aspect_ratio=decrease:force_divisible_by=2",
          "-c:v","libx264","-pix_fmt","yuv420p","-preset","ultrafast","-crf","24","-c:a","aac",
          "-movflags","+faststart","prep.mp4"],folder)
        (folder/"prep.mp4").replace(folder/"preview.mp4")
        return {"ok":True}
    except eng.MediaError as e: raise HTTPException(400,str(e))
    finally:
        with lock: j.pop("previewing",None)

def execute(key):
    folder=path(key)
    j=get(key)
    rev=j["revision"]+1
    out=folder/f"v{rev}"
    def check():
        if j["status"]=="canceling": raise Canceled()
    def progress(value,stage,note=""):
        with lock:
            check()
            j.update(status="working",progress=max(j["progress"],int(value)),stage=stage,note=note)
    final={}
    try:
        check()
        out.mkdir(exist_ok=True)
        progress(3,"提取音频")
        opts=j["options"]
        duration=j["info"]["duration"]
        if j.get("pending"):
            rows=[dict(r) for r in j["pending"]]
        else:
            rows=eng.translate(folder,duration,progress,check)
            with lock:
                j["pending"]=[dict(r) for r in rows]
                save(j)
        check()
        use_original=opts["voice"]=="original"
        if opts["music"] or use_original: eng.separate(folder,progress,check)
        clips=ref=None
        if use_original:
            clips,ref=original.prepare(folder,out,rows,duration,opts,progress,check)
        fast=eng.dub(folder,rows,duration,opts["voice"],progress,check,clips)
        eng.captions(out,rows,j["info"],opts)
        eng.render(folder,out,j["info"],opts,progress,check)
        final=dict(status="done",progress=100,stage="翻译完成",revision=rev,rows=rows,fast=fast,pending=None,used=opts.copy(),reference=ref,error="")
    except Canceled:
        final=dict(status="canceled",stage="已取消",error="")
    except eng.MediaError as exc:
        final=dict(status="failed",stage="翻译失败",error=str(exc))
    except Exception:
        logging.exception("job %s",key)
        final=dict(status="failed",stage="翻译失败",error="处理时遇到问题，请重试，或在 data/server.log 中查看原因。")
    finally:
        for n in ("dub.wav","speech.wav"):
            try: (folder/n).unlink(missing_ok=True)
            except OSError: pass
        with lock:
            if j["status"]=="canceling": final=dict(status="canceled",stage="已取消",error="")
            if final.get("status")!="done":
                shutil.rmtree(out,ignore_errors=True)
            elif rev>1:
                shutil.rmtree(folder/f"v{rev-1}",ignore_errors=True)
            j.update(**final,note="")
            save(j)

@app.post("/api/jobs/{key}/start")
def start(key:str,spec:Details):
    with lock:
        j=get(key)
        if j["status"] in BUSY: raise HTTPException(409,"这个任务正在处理。")
        opt=spec.options.model_dump()
        if opt["voice"]=="original":
            if not original.available(): raise HTTPException(400,"本机原音色模型不可用，请检查 IndexTTS2 目录。")
            if opt["sampleStart"] is not None and opt["sampleStart"]>j["info"]["duration"]-.55:
                raise HTTPException(400,"参考时段过短，请在视频中选取更靠前的时段。")
        if opt['mask'] and not opt["height"]/2<=opt["position"]<=100-opt["height"]/2:
            raise HTTPException(400,"请将字幕遮盖区域放在画面内。")
        if spec.texts is not None:
            if len(spec.texts)!=len(j["rows"]) or not spec.texts: raise HTTPException(400,"请刷新后再校对。")
            rows=[]
            for idx,(text,r) in enumerate(zip(spec.texts,j["rows"])):
                clean=" ".join(text.split())
                if not re.search(r"[A-Za-z0-9]",clean) or len(clean)>max(800,len(r["text"])):
                    raise HTTPException(400,f"请检查第 {idx+1} 句的英文内容。")
                rows.append(dict(r,text=clean))
            j["pending"]=rows
        elif not j.get("pending") and j["rows"]: j["pending"]=j["rows"]
        j.update(options=opt,status="queued",progress=1,stage="等待处理",error="",note="")
        save(j)
        worker.submit(execute,key)
        return {"id":key}

@app.post("/api/jobs/{key}/cancel")
def cancel(key:str):
    with lock:
        j=get(key)
        if j["status"] in BUSY:
            j.update(status="canceling",stage="正在取消",note="")
        return {"ok":True}

@app.delete("/api/jobs/{key}")
def remove(key:str):
    with lock:
        j=get(key)
        if j["status"] in BUSY or j.get("previewing"): raise HTTPException(409,"请等待处理结束后再删除。")
        try: shutil.rmtree(path(key))
        except OSError: raise HTTPException(409,"文件正在使用，请关闭播放窗口后重试。")
        del jobs[key]
        return {"ok":True}

@app.get("/api/jobs/{key}/sample")
def sample(key:str,start:float,length:float):
    with lock:
        j=get(key)
        if not 0<=start<j["info"]["duration"] or not 1<=length<=10:
            raise HTTPException(400,"取样范围无效。")
    try:
        audio=eng.run(eng.FF+["-ss",str(start)]+eng.source("input")+["-map","0:a:0",
                   "-t",str(length),"-ac","1","-ar","24000","-f","mp3","pipe:1"],path(key),timeout=30)
        return Response(content=audio,media_type="audio/mpeg")
    except eng.MediaError as ex: raise HTTPException(400,str(ex))

@app.get("/api/jobs/{key}/file/{kind}")
def media(key:str,kind:str,download:int=0):
    with lock:
        j=get(key)
        folder=path(key)
        if kind in ("cover","preview","input"):
            filename={"cover":"cover.jpg","input":"input","preview":"preview.mp4"}[kind]
            item=folder/filename
            if kind=="input":
                mime={".webm":"video/webm",".mkv":"video/x-matroska",".avi":"video/x-msvideo",".mov":"video/quicktime"}.get(Path(j['name']).suffix.lower(),"video/mp4")
            else: mime="image/jpeg" if kind=="cover" else "video/mp4"
        elif kind=="reference" and j.get("reference") and j["revision"]:
            item=folder/f"v{j['revision']}"/"reference.wav"
            mime="audio/wav"
        elif kind in ("mp4","mp3","srt") and j["revision"]:
            item=folder/f"v{j['revision']}"/("english."+kind)
            mime={"mp4":"video/mp4","mp3":"audio/mpeg","srt":"application/x-subrip"}[kind]
        else: raise HTTPException(404,"文件尚未生成。")
        if not item.is_file(): raise HTTPException(404,"文件不存在。")
        name=Path(j["name"]).stem+"_EN."+kind if download and kind in ("mp4","mp3","srt") else None
        return FileResponse(item,media_type=mime,filename=name)
