"""Create the preview clips locally, without distributing voice recordings."""
import os
from pathlib import Path
import numpy as np
import soundfile as sf
import engine
import original

def main():
    root=Path(__file__).resolve().parent
    path=root/"models"
    voices = {v:np.fromfile(path/(v+".bin"),dtype="<f4").reshape(-1,1,256) for v in engine.VOICES}
    tmp=path/"new-voices.npz"
    np.savez(tmp,**voices)
    tmp.replace(path/"voices.npz")
    for voice in engine.VOICES:
        audio=engine.speak("A warm cup of tea makes every afternoon a little brighter.",voice)
        sf.write(root/"static"/(voice+".wav"),audio,engine.RATE)
    print("原视频音色可用。" if original.available() else
          "四种固定音色可用。要保留原音色，请按 README 配置 ASMR-Dubber 的 IndexTTS2。")


if __name__=="__main__":
    main()
