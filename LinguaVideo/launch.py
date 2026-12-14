from pathlib import Path
import os, sys, socket, webbrowser, threading, urllib.request, time, json
from datetime import datetime
BASE=Path(__file__).resolve().parent
os.chdir(BASE)
os.environ["PATH"]=str(BASE/"tools")+os.pathsep+os.environ["PATH"]
PORT=int(os.getenv("SHENGDU_PORT","17926"))
URL=f"http://127.0.0.1:{PORT}/"

def online():
    try:
        with urllib.request.urlopen(URL+"api/status",timeout=1) as resp:
            return json.load(resp).get("app")=="shengdu-local"
    except Exception:
        return False

def open_page():
    for _ in range(80):
        if online():
            webbrowser.open(URL)
            return
        time.sleep(.25)

if __name__=="__main__":
    if "--stop" in sys.argv:
        if online():
            req=urllib.request.Request(URL+"api/stop",headers={"X-Shengdu":"1"},method="POST")
            try:
                with urllib.request.urlopen(req,timeout=5) as response:
                    print("正在关闭声渡本地服务。")
            except urllib.error.HTTPError as err:
                print(json.load(err).get("detail","关闭失败。"))
                sys.exit(1)
        else:
            print("本地服务未启动。")
        sys.exit(0)
    auto="--no-browser" not in sys.argv
    if online():
        if auto: webbrowser.open(URL)
        sys.exit(0)
    import uvicorn
    from app import app
    if auto: threading.Thread(target=open_page,daemon=True).start()
    print("\n  声渡  |  视频翻译工作台\n  "+URL+"\n\n  使用期间请保留此窗口。关闭窗口即可停止服务。\n",flush=True)
    app.state.server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=PORT,access_log=False,log_level="warning"))
    app.state.server.run()
