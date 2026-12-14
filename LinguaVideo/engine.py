"""Local Mandarin to English dubbing pipeline. All file paths are internal."""
import gc, json, math, os, re, subprocess, sys, time, hashlib, textwrap, logging
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
for folder in (Path(sys.prefix) / "Lib/site-packages/nvidia").glob("*/bin"):
    os.environ["PATH"] = str(folder) + os.pathsep + os.environ["PATH"]
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
import numpy as np
import soundfile as sf

RATE = 24000
VOICES = ("af_heart", "am_michael", "bf_emma", "bm_george")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TTS = None

class MediaError(Exception):
    pass

def run(cmd, cwd=None, timeout=None, data=None):
    proc = subprocess.run(cmd, cwd=cwd, input=data, capture_output=True, timeout=timeout, creationflags=FLAGS)
    if proc.returncode:
        logging.error("media tool: %s", proc.stderr[-2200:].decode(errors="replace"))
        raise MediaError("媒体处理失败，请确认视频能正常播放，且磁盘空间充足。")
    return proc.stdout

FF = ["ffmpeg","-hide_banner","-v","error","-nostdin","-y"]
def source(path):
    return ["-protocol_whitelist","file,pipe","-format_whitelist","mov,matroska,webm,avi,flv,mpegts,asf,mpeg","-i",str(path)]

def inspect_video(folder):
    try:
        probe = json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",
                                *source(folder/"input")],timeout=60))
        video = next(s for s in probe["streams"] if s["codec_type"]=="video" and not s.get("disposition",{}).get("attached_pic"))
        duration = float(video.get("duration") or probe["format"]["duration"])
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError()
        w,h = int(video["width"]),int(video["height"])
        rotation = next((int(v["rotation"]) for v in video.get("side_data_list",[]) if "rotation" in v), 0)
        if rotation % 180: w,h = h,w
        if min(w,h)<2: raise ValueError()
    except (StopIteration, ValueError, KeyError, MediaError, subprocess.TimeoutExpired):
        raise MediaError("无法读取视频，请选择完整的 MP4、MOV、MKV、AVI 或 WebM 视频。")
    if not any(s["codec_type"]=="audio" for s in probe["streams"]):
        raise MediaError("这段视频没有音轨，请选择带有中文人声的视频。")
    run(FF+["-ss",str(min(.45,duration/4)),*source("input"),"-map",f"0:{video['index']}",
            "-frames:v","1","-vf","scale=640:-2","-q:v","3","cover.jpg"],folder,timeout=60)
    return dict(width=w,height=h,duration=round(duration,3),stream=video["index"])

def session(file):
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads = min(6,os.cpu_count() or 4)
    opts.inter_op_num_threads = 1
    opts.log_severity_level=3
    opts.add_session_config_entry("session.intra_op.allow_spinning","0")
    return ort.InferenceSession(str(MODELS/file),opts,providers=["CPUExecutionProvider"])

def speak(text,voice):
    global TTS
    if TTS is None:
        from kokoro_onnx import Kokoro
        TTS = Kokoro.from_session(session("kokoro.onnx"),str(MODELS/"voices.npz"))
    clean = re.sub(r'[\[\]{}<>♪♫#*_~]+',' ',text)
    clean = re.sub(r"(?<=\d)%", " percent", clean).replace("&"," and ")
    try:
        a,sr = TTS.create(clean.strip(),voice=voice,lang="en-gb" if voice.startswith("b") else "en-us",speed=1.0)
    except ValueError as e:
        raise MediaError("有一句文字无法朗读，请检查英文内容。") from e
    a = np.asarray(a,dtype=np.float32)
    keep = np.flatnonzero(abs(a)>.009)
    if not len(keep): raise MediaError("有一句配音为空，请检查英文内容。")
    a = a[max(0,keep[0]-900):keep[-1]+1600].copy()
    a *= min(.93/max(float(np.max(abs(a))),1e-6), .126/max(float(np.sqrt(np.mean(a*a))),1e-6))
    return a

def fit(a, samples):
    if len(a)<=samples: return a, 1.
    ratio = len(a)/max(1,samples)
    filters = []
    speed = ratio*1.01
    while speed>2:
        filters.append("atempo=2")
        speed/=2
    filters.append(f"atempo={speed:.6f}")
    pcm = ["-f","f32le","-ar",str(RATE),"-ac","1"]
    b=run(FF+pcm+["-i","pipe:0","-af",",".join(filters)]+pcm+["pipe:1"],data=a.tobytes())
    out = np.frombuffer(b,dtype=np.float32)[:samples].copy()
    if len(out)<min(1000,samples//2):
        raise MediaError("句子过长，当前时段无法容纳，请先缩短英文。")
    count = min(len(out),240)
    out[-count:] *= np.linspace(1.,0.,count)
    return out,ratio

def translate(folder,duration,progress,check):
    from faster_whisper import WhisperModel
    import ctranslate2
    run(FF+source("input")+["-map","0:a:0","-af","aresample=async=1:first_pts=0","-ar","16000",
                              "-ac","1","-t",str(duration),"speech.wav"],folder)
    check()
    def recognize(device):
        progress(7,"载入翻译模型" if device=="cuda" else "载入翻译模型（CPU）")
        model=WhisperModel(str(MODELS/"whisper"),device=device,cpu_threads=6,local_files_only=True,
                           compute_type="int8_float16" if device=="cuda" else "int8")
        segments,_=model.transcribe(str(folder/"speech.wav"),language="zh",task="translate",beam_size=5,
                                    vad_filter=True,vad_parameters=dict(min_silence_duration_ms=1800),
                                    temperature=[0.,.2,.4],condition_on_previous_text=False)
        progress(10,"识别中文并翻译")
        rows=[]
        for s in segments:
            check()
            text=re.sub(r"\s+"," ",s.text).strip()
            if not re.search(r"[A-Za-z0-9]",text) or s.start>=duration: continue
            if s.no_speech_prob>.8 and s.avg_logprob<-.6: continue
            start=max(0,round(s.start,3))
            end=round(min(duration,s.end),3)
            if end-start<.24 and rows:
                rows[-1]["text"]+=" "+text
                rows[-1]["end"]=max(rows[-1]["end"],end)
                continue
            if rows:
                if start-rows[-1]["start"]<.35:
                    rows[-1]["text"]+=" "+text
                    rows[-1]["end"]=max(rows[-1]["end"],end)
                    continue
                rows[-1]["end"]=min(rows[-1]["end"],start)
            rows.append({"start":start,"end":min(duration,max(start+.24,end)),"text":text})
            progress(10+26*end/duration,"识别中文并翻译",f"已翻译 {len(rows)} 句")
        del model
        return split_long(rows,folder/"speech.wav")
    try:
        cuda_runtime=Path(sys.prefix)/"Lib/site-packages/nvidia/cublas/bin/cublas64_12.dll"
        if cuda_runtime.exists() and ctranslate2.get_cuda_device_count():
            try: rows=recognize("cuda")
            except (RuntimeError,OSError):
                logging.exception("GPU unavailable, retrying on CPU")
                gc.collect()
                rows=recognize("cpu")
        else: rows=recognize("cpu")
    finally:
        (folder/"speech.wav").unlink(missing_ok=True)
        gc.collect()
    if not rows: raise MediaError("没有识别到可翻译的中文语音，请检查人声音量，或换一段视频。")
    return rows

def split_long(rows,file):
    # Some recordings produce one time code spanning several spoken clauses.
    # Prefer a nearby acoustic pause when a split is necessary.
    result=[]
    with sf.SoundFile(file) as wav:
        for r in rows:
            dt=r["end"]-r["start"]
            if dt<5.2 or len(r["text"])<54:
                result.append(r)
                continue
            parts=re.split(r"(?<=[.!?,;:])\s+",r["text"])
            phrases=[]
            for part in parts:
                bits=textwrap.wrap(part,78,break_long_words=False,break_on_hyphens=False)
                for bit in bits:
                    if phrases and (len(phrases[-1])<17 or len(bit)<12):
                        phrases[-1]+=" "+bit
                    else: phrases.append(bit)
            if len(phrases)<2:
                result.append(r)
                continue
            wav.seek(round(r["start"]*wav.samplerate))
            pcm=wav.read(round(dt*wav.samplerate),dtype="float32")
            level=np.sqrt(np.mean(pcm[:len(pcm)//320*320].reshape(-1,320)**2,axis=1))
            silence=level<max(.007,np.percentile(level,80)*.15)
            edges=np.flatnonzero(np.diff(np.r_[False,silence,False].astype(int))).reshape(-1,2)
            pauses=[(a*.02,b*.02) for a,b in edges if b-a>=12]
            before=0
            for i,text in enumerate(phrases):
                if i+1==len(phrases): end=dt
                else:
                    approx=dt*sum(map(len,phrases[:i+1]))/sum(map(len,phrases))
                    near=[(a,b) for a,b in pauses if a>before+.7 and b<dt-.75 and abs((a+b)/2-approx)<1.25]
                    end=after=approx
                    if near:
                        a,b=min(near,key=lambda p:abs(sum(p)/2-approx)-.42*(p[1]-p[0]))
                        end,after=a+.06,b-.06
                if end-before<.3 and result:
                    result[-1]["text"]+=" "+text
                    result[-1]["end"]=max(result[-1]["end"],round(r["start"]+end,3))
                else:
                    result.append(dict(start=round(r["start"]+before,3),end=round(r["start"]+end,3),text=text))
                if i+1<len(phrases): before=max(before,after)
    return result

def separate(folder,progress,check):
    """MDX-Net Inst HQ 4, streaming overlap-add at 44.1 kHz."""
    final=folder/"music.flac"
    if final.is_file(): return
    progress(37,"分离背景音乐")
    net=session("instrumental.onnx")
    wav=folder/"stereo.wav"
    run(FF+source("input")+["-map","0:a:0","-af","aresample=async=1:first_pts=0",
                              "-ar","44100","-ac","2","-rf64","auto",wav.name],folder)
    n,hop,bins=5120,1024,2560
    block=hop*255
    margin=hop*12
    stride=block-2*margin
    win=np.hanning(n+1)[:-1].astype(np.float32)
    weight=np.zeros(block+n,np.float32)
    for i in range(256):
        weight[i*hop:i*hop+n]+=win*win
    def extract(audio):
        padded=np.pad(audio,((0,0),(n//2,n//2)),mode="reflect")
        frames=np.lib.stride_tricks.sliding_window_view(padded,n,axis=1)[:,::hop,:]
        stft=np.fft.rfft(frames*win,axis=-1)[:,:,:bins].transpose(0,2,1)
        x=np.stack([stft.real,stft.imag],1).reshape(1,4,bins,256).astype(np.float32)
        x[:,:,:3]=0
        y=net.run(None,{net.get_inputs()[0].name:x})[0].reshape(2,2,bins,256)
        spec=(y[:,0]+1j*y[:,1]).transpose(0,2,1)
        frames=np.fft.irfft(spec,n=n,axis=-1)*win
        out=np.zeros((2,block+n),np.float32)
        for i in range(256):
            out[:,i*hop:i*hop+n]+=frames[:,i]
        return (out[:,n//2:-n//2]/weight[n//2:-n//2]*1.019).T
    try:
        with sf.SoundFile(wav) as f, sf.SoundFile(folder/"partial.flac","w",44100,2) as dest:
            for start in range(0,len(f),stride):
                check()
                f.seek(max(0,start-margin))
                left=max(0,margin-start)
                chunk=f.read(block-left,dtype="float32").T
                chunk=np.pad(chunk,((0,0),(left,block-left-chunk.shape[1])))
                dest.write(extract(chunk)[margin:margin+min(len(f)-start,stride)])
                progress(37+15*min(1,(start+stride)/len(f)),"分离背景音乐")
        (folder/"partial.flac").replace(final)
    finally:
        wav.unlink(missing_ok=True)
        (folder/"partial.flac").unlink(missing_ok=True)

def dub(folder,rows,duration,voice,progress,check,original_clips=None):
    cache=folder/"clips"
    cache.mkdir(exist_ok=True)
    fast=0
    with sf.SoundFile(folder/"dub.wav","w",RATE,1,subtype="PCM_16",format="RF64") as out:
        for i,row in enumerate(rows):
            check()
            progress(76+4*i/len(rows) if original_clips else 53+26*i/len(rows),"同步原音色配音" if original_clips else "生成英文配音",f"第 {i+1} / {len(rows)} 句")
            key=hashlib.sha256((voice+"\0"+row["text"]).encode()).hexdigest()
            path=original_clips[i] if original_clips else cache/(key+".wav")
            if path.exists(): a,_=sf.read(path,dtype="float32")
            else:
                if voice=="original": raise MediaError("原音色配音未完成，请重试。")
                a=speak(row["text"],voice)
                sf.write(path,a,RATE)
            start=int(row["start"]*RATE)
            next_start=rows[i+1]["start"] if i+1<len(rows) else duration
            end=max(row["end"],min(next_start,row["end"]+.5))
            span=int(end*RATE)-start
            a,speed=fit(a,max(span-1000,span*9//10))
            row["fast"]=speed>1.5
            if row["fast"]: fast+=1
            out.seek(start)
            out.write(a)
            row["end"]=round(min(next_start,max(row["end"],(start+len(a))/RATE)),3)
        if out.tell()<int(duration*RATE):
            out.seek(int(duration*RATE)-1)
            out.write(np.zeros(1,np.float32))
    return fast


def timestamp(t,ass=False):
    factor=100 if ass else 1000
    sec,part=divmod(round(t*factor),factor)
    hour,sec=divmod(sec,3600)
    minute,sec=divmod(sec,60)
    if ass: return f"{hour}:{minute:02}:{sec:02}.{part:02}"
    return f"{hour:02}:{minute:02}:{sec:02},{part:03}"

def captions(out,rows,info,opt):
    w,h=info["width"],info["height"]
    size=round(min(h*.056,w*.054),1)
    chars=max(16,int(.88*w/(size*.50)))
    if opt["mask"]:
        size=min(size,h*opt["height"]/100*.445)
        center=h*opt["position"]/100
    else:
        center=h*.885
    ass=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: EN,Arial,{size},&H00FFFFFF,&H00FFFFFF,&H00131621,&H70000000,-1,0,0,0,100,100,0,0,1,{round(size*.055,2)},{round(size*.025,2)},5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    srts=[]
    for row in rows:
        words=textwrap.wrap(row["text"],width=chars,break_on_hyphens=False) or [row['text']]
        groups=[words[i:i+2] for i in range(0,len(words),2)]
        weights=[len(' '.join(g)) for g in groups]
        start=row["start"]
        for j,g in enumerate(groups):
            end=row["start"]+(row["end"]-row["start"])*sum(weights[:j+1])/sum(weights)
            clean=[re.sub(r"[\\{}<>]","",a) for a in g]
            srts.append(f"{len(srts)+1}\n{timestamp(start)} --> {timestamp(end)}\n"+"\n".join(clean)+"\n")
            pos=r"{\pos("+str(w//2)+","+str(round(center))+")}"
            ass+=f"Dialogue: 0,{timestamp(start,True)},{timestamp(end,True)},EN,,0,0,0,,{pos}"+r"\N".join(clean)+"\n"
            start=end
    (out/"english.srt").write_text("\n".join(srts),encoding="utf-8")
    (out/"english.ass").write_text(ass,encoding="utf-8")

def render(folder,out,info,opt,progress,check):
    duration=info["duration"]
    vf=["pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    if opt["mask"]:
        top=(opt["position"]-opt["height"]/2)/100
        vf.append(f"drawbox=x=0:y=ih*{top:.5f}:w=iw:h=ih*{opt['height']/100:.5f}:color=0x101620@1:t=fill")
    if opt["subtitles"]: vf.append(f"ass={out.name}/english.ass")
    cmd=FF+source("input")+["-i","dub.wav"]
    if opt["music"]:
        cmd+=["-i","music.flac","-filter_complex",
              "[1:a]aresample=44100,pan=stereo|c0=c0|c1=c0[en];[2:a]volume=0.48[bg];[en][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94:latency=1[mix]"]
        audio="[mix]"
    else: audio="1:a:0"
    cmd += ["-map",f"0:{info['stream']}","-map",audio,"-vf",",".join(vf),"-c:v","libx264",
            "-preset","veryfast","-crf","18","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k",
            "-metadata:s:a:0","language=eng","-map_metadata","-1","-map_chapters","-1","-t",str(duration),
            "-movflags","+faststart","-progress","pipe:1",str(out/"english.mp4")]
    progress(81,"合成英文视频")
    with (folder/"render.log").open("wb") as log:
        proc=subprocess.Popen(cmd,cwd=folder,stdout=subprocess.PIPE,stderr=log,creationflags=FLAGS)
        try:
            for line in proc.stdout:
                check()
                if line.startswith(b"out_time_us="):
                    try: seconds=int(line.strip().split(b"=")[1])/1e6
                    except ValueError: continue
                    progress(81+min(17,17*seconds/duration),"合成英文视频")
            if proc.wait()!=0: raise MediaError("视频合成失败，请检查视频格式和剩余磁盘空间。")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    run(FF+["-i","dub.wav","-c:a","libmp3lame","-q:a","2",str(out/"english.mp3")],folder)
    check()
    if not (out/"english.mp4").stat().st_size: raise MediaError("未生成视频，请重试。")
