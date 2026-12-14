"""Cross-language dubbing from a local source recording, via IndexTTS2."""
from pathlib import Path
import os, subprocess, sys, hashlib, json, logging, time, re
import numpy as np
import soundfile as sf
import soxr
from engine import MediaError, FF, run, source, RATE, FLAGS

PROJECT=Path(__file__).resolve().parent.parent
SETTING=PROJECT/"dubber.path"
local_root=SETTING.read_text(encoding="utf-8-sig").strip().strip('"') if SETTING.is_file() else ""
BASE=Path(os.environ.get("SHENGDU_DUBBER") or local_root or PROJECT/"asmr-dubber").expanduser().resolve()
ROOT=BASE/".asmr-dubber/runtimes/index-tts"
PY=ROOT/".venv/Scripts/python.exe"
WORKER=BASE/"src/asmr_dubber/indextts2_worker.py"
MODEL=ROOT/"checkpoints"

def available():
    return all(f.is_file() for f in (PY, WORKER, MODEL/"gpt.pth", MODEL/"s2mel.pth",
                 MODEL/"config.yaml", MODEL/"hf_cache/bigvgan/bigvgan_generator.pt",
                 MODEL/"hf_cache/w2v-bert-2.0/model.safetensors", MODEL/"hf_cache/campplus_cn_common.bin",
                 MODEL/"hf_cache/semantic_codec_model.safetensors"))

def _vocals(folder,start,length):
    offset=["-ss",f"{start:.4f}"] if start else []
    chain=("[0:a:0]aresample=44100:async=1:first_pts=0,aformat=channel_layouts=stereo[src];"
           "[1:a]volume=-1[bg];[src][bg]amix=inputs=2:normalize=0:duration=first,"
           "highpass=f=70,aresample=24000,aformat=channel_layouts=mono[out]")
    wav=run(FF+offset+source("input")+offset+["-i","music.flac","-filter_complex",chain,
             "-map","[out]","-t",f"{length:.4f}","-f","f32le","pipe:1"],folder)
    return np.frombuffer(wav,dtype="<f4")

def reference(folder,rows,duration,opts,check):
    from faster_whisper.vad import get_speech_timestamps
    manual=opts.get("sampleStart") is not None
    offset=opts.get("sampleStart") if manual else max(0,rows[0]["start"]-1.)
    length=min(duration-offset,opts.get("sampleLength",6) if manual else 70)
    key=f"original-v2-{offset:.3f}-{length:.3f}-{manual}"
    record=folder/("ref-"+hashlib.sha256(key.encode()).hexdigest()[:20]+".json")
    if record.is_file() and record.with_suffix(".wav").is_file():
        return record.with_suffix(".wav"),json.loads(record.read_text())
    check()
    y=_vocals(folder,offset,length)
    if len(y)<RATE*.55 or np.max(abs(y))<.002:
        raise MediaError("参考片段人声太少，请在「选原声」里选择有说话声的时段。")
    speech=get_speech_timestamps(soxr.resample(y,RATE,16000),threshold=.36,
                min_speech_duration_ms=200,min_silence_duration_ms=620,
                max_speech_duration_s=8.5,speech_pad_ms=110)
    candidates=[]
    for s in speech:
        a,b=int(s['start']*1.5),min(len(y),int(s['end']*1.5))
        clip=y[a:b]
        n=len(clip)//480
        if n<16: continue
        energy=np.sqrt(np.mean(clip[:n*480].reshape(n,480)**2,axis=1))
        level=np.percentile(energy,85)
        if level<.001: continue
        active=np.mean(energy>max(level*.095,.0007))
        rating=min(5.5,len(clip)/RATE)*.58+active*1.4+min(.8,level*12)
        candidates.append((rating,a,b))
    if manual:
        if not candidates:
            raise MediaError("所选时段没有检测到清晰人声，请更换参考片段。")
        a,b=candidates[0][1],candidates[-1][2]
    elif candidates:
        _,a,b=max(candidates)
        # With very short phrasing, keep adjacent pieces of the same passage.
        if b-a<2.7*RATE:
            for _,x,z in sorted(candidates,key=lambda t:min(abs(t[1]-b),abs(a-t[2]))):
                if (abs(x-b)<1.6*RATE or abs(a-z)<1.6*RATE) and max(b,z)-min(a,x)<8*RATE:
                    a,b=min(a,x),max(b,z)
                    if b-a>=4*RATE: break
    else:
        raise MediaError("未能提取清晰人声，请在「选原声」里指定一段单人说话的视频。")
    if b-a<.55*RATE: raise MediaError("人声片段太短，请选择更长的单人说话片段。")
    x=y[a:b].copy()
    x*=min(.89/max(abs(x).max(),.001),.115/max(np.sqrt(np.mean(x*x)),.001))
    x[:240]*=np.linspace(0,1,240)
    x[-240:]*=np.linspace(1,0,240)
    sf.write(record.with_suffix(".wav"),x,RATE)
    meta={"start":round(offset+a/RATE,3),"end":round(offset+b/RATE,3),"manual":manual}
    record.write_text(json.dumps(meta))
    return record.with_suffix(".wav"),meta

def _worker(folder,tasks,progress,check,device):
    batch=folder/"requests.jsonl"
    batch.write_text(''.join(json.dumps(t,ensure_ascii=False)+'\n' for t in tasks),encoding="utf-8")
    env=os.environ.copy()
    env.update(PYTHONUTF8="1",PYTHONNOUSERSITE="1",PYTHONPATH=str(ROOT),
           HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",
           HF_HUB_CACHE=str(MODEL/"hf_cache"),ASMR_DUBBER_INDEXTTS2_LOW_VRAM="1",
           OMP_NUM_THREADS="5",MKL_NUM_THREADS="5",PYTORCH_CUDA_ALLOC_CONF="max_split_size_mb:128")
    env["PATH"]=os.pathsep.join([str(PY.parent),str(ROOT/".venv/Lib/site-packages/torch/lib")]+
                       [x for x in env["PATH"].split(os.pathsep) if "site-packages\\nvidia" not in x.lower()])
    for key in list(env):
        if key.endswith("_API_KEY") or key in ("VIRTUAL_ENV","PYTHONHOME"): env.pop(key)
    cmd=[str(PY),"-u","-X","utf8",str(WORKER),"--batch-file",str(batch),
         "--model-dir",str(MODEL),"--device",device,"--fp16" if device=="cuda" else "--no-fp16"]
    label="原音色英文配音"+("（CPU）" if device=="cpu" else "")
    log=folder/"voice.log"
    start=time.monotonic()
    try:
        with log.open("wb") as output:
            proc=subprocess.Popen(cmd,cwd=ROOT,env=env,creationflags=FLAGS,stdout=output,stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL)
            try:
                done=0
                while proc.poll() is None:
                    check()
                    if time.monotonic()-start>max(1200,600*len(tasks)):
                        raise MediaError("原音色合成等待过久，请重试。")
                    while done<len(tasks) and Path(tasks[done]['output']).is_file():
                        done+=1
                    if done==0 and b'IndexTTS2 ready' not in log.read_bytes()[-6000:]:
                        progress(55,"载入原音色模型",f"正在准备 {len(tasks)} 句英文 · 已用 {int(time.monotonic()-start)} 秒")
                    else:
                        progress(56+19*done/len(tasks),label,f"第 {min(done+1,len(tasks))} / {len(tasks)} 句")
                    time.sleep(.6)
            finally:
                if proc.poll() is None:
                    if os.name=="nt":
                        subprocess.run(["taskkill.exe","/PID",str(proc.pid),"/T","/F"],capture_output=True,creationflags=FLAGS)
                    if proc.poll() is None: proc.kill()
                    proc.wait()
        return proc.returncode
    finally:
        batch.unlink(missing_ok=True)

def prepare(folder,out,rows,duration,opts,progress,check):
    if not available(): raise MediaError("本机原音色模型不可用，请检查 IndexTTS2 所在目录。")
    progress(52,"提取原视频音色")
    ref,meta=reference(folder,rows,duration,opts,check)
    (out/"reference.wav").write_bytes(ref.read_bytes())
    key=hashlib.sha256(ref.read_bytes()).hexdigest()
    cache=folder/"clips"
    cache.mkdir(exist_ok=True)
    tasks={}
    paths=[]
    for i,r in enumerate(rows):
        target=min(rows[i+1]["start"] if i+1<len(rows) else duration,r["end"]+.35)-r["start"]
        target=round(max(.45,target-.045),2)
        text=" ".join(r["text"].split())
        if text[-1] not in ".!?": text=text.rstrip(",;:")+"."
        ident=hashlib.sha256(f"idx2-v1|{key}|{target}|{text}".encode()).hexdigest()
        raw=cache/(ident+".raw.wav")
        path=cache/(ident+".wav")
        paths.append(path)
        if not path.is_file():
            tasks[ident]=dict(id=ident,text=text,voice=str(ref),output=str(raw),
                    target_duration_seconds=target,seed=313,temperature=.72,top_p=.82,
                    max_mel_tokens=min(1500,max(350,int((len(text)/8+2)*65))),num_beams=3)
    if tasks:
        check()
        gc_tasks=list(tasks.values())
        status=_worker(folder,gc_tasks,progress,check,"cuda")
        if status:
            log=(folder/"voice.log").read_text(encoding="utf-8",errors="replace")[-8000:].lower()
            if any(t in log for t in ("out of memory","cuda was selected","cuda error","cublas_status_alloc","cudnn_status_alloc")):
                logging.warning("retrying IndexTTS on CPU")
                check()
                status=_worker(folder,gc_tasks,progress,check,"cpu")
        if status:
            raise MediaError("原音色合成失败，请查看任务目录下的 voice.log。可以重新指定清晰的人声片段再试。")
        for task in gc_tasks:
            check()
            raw=Path(task["output"])
            y,sr=sf.read(raw,dtype="float32",always_2d=True)
            x=soxr.resample(y.mean(axis=1),sr,RATE)
            idx=np.flatnonzero(np.abs(x)>max(.002,.015*np.max(np.abs(x),initial=0.)))
            if len(idx)<60: raise MediaError("原音色合成没有生成人声，请换一段参考人声。")
            a=x[max(0,idx[0]-780):idx[-1]+1350].copy()
            a*=min(.93/max(abs(a).max(),.001),.122/max(np.sqrt(np.mean(a*a)),.001))
            sf.write(cache/(task["id"]+".tmp.wav"),a,RATE)
            (cache/(task["id"]+".tmp.wav")).replace(cache/(task["id"]+".wav"))
            raw.unlink(missing_ok=True)
    return paths,meta
