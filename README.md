# 声渡 · 中文视频转英文

在 Windows 的浏览器里拖入一段普通话视频，选择英文音色，生成带配音和同步字幕的 MP4。可以保留背景音乐，逐句校对译文，单独导出 SRT 和 MP3。视频、参考人声和历史任务都在本机处理。

**[下载 Windows x64 安装包](https://github.com/al35f/shengdu/releases/latest/download/Shengdu-Windows-x64.zip)**　·　[版本与校验值](https://github.com/al35f/shengdu/releases/latest)　·　[配置原视频音色](#原视频音色)

![声渡视频翻译工作台](docs/workbench.png)

## 安装与启动

需要 Windows 10 或 11 x64 和 [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/)。建议预留 10 GB 以上空间，长视频和可选的原音色模型会占用额外空间。

1. 下载 ZIP，**先解压**到可写的短路径，例如 `D:\Shengdu`。
2. 双击 **`install.cmd`**。首次安装需要联网，脚本会创建独立的 Python 环境，检查 FFmpeg，下载并校验约 3.25 GB 的基础模型。下载中断后可再次运行。
3. 双击 **`start.cmd`**，浏览器会打开 [本机工作台](http://127.0.0.1:17926/)。在使用期间保留服务窗口。完成任务后可双击 `stop.cmd`。
4. 选择视频并点击「开始翻译」。任务完成后点击时间段试听，在右侧修改英文，再点「重新生成」。需要保留上个版本时请先下载。

安装包包含源码和安装脚本。权重、Python 运行环境、FFmpeg 以及视频和音频素材都不在仓库中。基础版有四种英文音色，支持 CPU。检测到 `nvidia-smi` 时，安装程序会额外获取 NVIDIA 运行库以加速语音翻译。

## 原视频音色

要让英文配音保留中文说话人的音色，需要额外安装 **IndexTTS2**。请使用自己或已获授权的声音。每条视频使用一位说话人的音色，口音、语调和节奏可能与原声有差异。

1. 从 [ASMR-Dubber 发布页](https://github.com/EveningStudy/asmr-dubber/releases) 获取 Windows 版本，在其「模型」页完成 **IndexTTS2** 安装，并先确认可以合成声音。声渡使用该项目中的本地运行环境和 `indextts2_worker.py`，不需要开启另一个网页服务。
2. 在与 `start.cmd` 相同的目录创建纯文本文件 **`dubber.path`**，使用 UTF-8 保存，只写一行 ASMR-Dubber 根目录，例如 `D:\ASMR-Dubber`。该目录应包含 `src\asmr_dubber\indextts2_worker.py` 和 `.asmr-dubber\runtimes\index-tts`。也可通过环境变量 `SHENGDU_DUBBER` 指定。
3. 重启声渡。模型就绪时默认选中「原视频音色」，否则可直接用固定音色。多人片段请点「选原声」→「手动选段」，选择约 4 至 8 秒清晰的独白。完成后可用「听原声」核对取样。

原音色合成比固定音色慢，首次载入可能需要几分钟。它会先从声音里分离伴奏以提取参考人声。是否把伴奏混回成片，由「保留背景音乐」单独控制。

## 视频与字幕

| 选项 | 说明 |
| --- | --- |
| 视频输入 | MP4、MOV、M4V、MKV、AVI、WebM，单文件最大 2 GB。使用第一条音轨中的中文语音。 |
| 原有字幕 | 导出时移除独立字幕轨。若中文字幕已压进画面，可开启「遮盖原有字幕」并调节深色横条的位置与高度。无法还原被覆盖的底图。 |
| 添加英文字幕 | 将英文字幕直接压入成片。关闭后仍能单独下载 SRT。 |
| 下载 | H.264 / AAC 的 MP4、英文 SRT、纯英文配音 MP3。校对后可重新生成。 |
| 效果限制 | 根据语音生成译文，不翻译画面上其他文字。嘈杂音轨可能残留人声，建议复核专有名词、数字和语速偏快的句子。 |

## 数据和故障排查

- 服务只监听 `127.0.0.1`。不要把无账号验证的本机服务直接暴露到公网。处理视频无需云端 API 密钥。
- 上传的视频副本、参考人声、配音缓存和成片在 `LinguaVideo/data` 中。可从历史记录删除任务。删除不会影响原文件或已另存的成片。
- 首次安装从 PyPI、Hugging Face 和 GitHub 下载依赖。Whisper 主模型下载多次中断时，可从 ModelScope 续传，采用相同 SHA-256 校验。已有模型可用 `install.cmd --models-from "D:\old\LinguaVideo\models"` 校验复用。
- 仅用 CPU 安装可在终端运行 `install.cmd --cpu`。FFmpeg 需支持 libass、libx264 和 libmp3lame。如果下载失败，可自行将 `ffmpeg.exe` 和 `ffprobe.exe` 放入 `LinguaVideo/tools` 后重试。
- 端口冲突时可以设置 `SHENGDU_PORT`，启动和停止需使用同一端口。错误日志在 `LinguaVideo/data/server.log`，原音色任务日志在相应任务目录下的 `voice.log`。提交问题时请先移除私人信息。

## 源码与依赖

`LinguaVideo/app.py` 管理本机接口和任务队列，`engine.py` 处理翻译、分离、定时和合成，`original.py` 负责原音色，`static/` 是网页。Windows 安装使用 `windows-wheels.json` 和 `models.json` 中的版本、大小和 SHA-256。安装后可运行基础测试。

```bat
LinguaVideo\runtime\Scripts\python.exe -m unittest discover -s tests -v
```

感谢以下项目。模型和第三方软件按各自的许可和使用条件提供。

- 语音翻译采用 [faster-whisper](https://github.com/SYSTRAN/faster-whisper) 和 [Whisper large-v2](https://huggingface.co/Systran/faster-whisper-large-v2)。
- 固定音色使用 [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx)、[Kokoro-82M v1.0](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) 和 [eSpeak NG](https://github.com/espeak-ng/espeak-ng)。
- 原视频音色通过 [ASMR-Dubber](https://github.com/EveningStudy/asmr-dubber) 调用 [IndexTTS2](https://github.com/index-tts/index-tts)。
- 音乐分离使用 [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) 的 [MDX-Net Inst HQ 4](https://huggingface.co/aaatmy/uvr-mdx-net-onnx)。感谢 Anjok07、aufr33 和原架构作者 kuielab / Woosung Choi。
- 还使用 [FFmpeg](https://ffmpeg.org/) 的 [Gyan Windows 构建](https://github.com/GyanD/codexffmpeg/releases/tag/8.1.2)、FastAPI、Uvicorn、ONNX Runtime 和 CTranslate2。
