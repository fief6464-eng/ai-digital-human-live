# 实时真人数字人直播全链路（基于 LiveTalking + MuseTalk 1.5）

在开源项目 `lipku/LiveTalking` 基础上二次整合的**零云端渲染费、全自动互动直播解决方案**，适配 **抖音直播伴侣** 与 **微信视频号直播助手**。

## 核心能力

1. **高清本地数字人渲染（0 云端算力费）**
   * 基于 `MuseTalk 1.5` 本地 GPU 实时推理，配合 `web/live_stage.html` 纯净无边框自动连线舞台页（`object-fit: cover` 满画幅无黑边）。
2. **零显存语音合成（`sf_tts_proxy.py`）**
   * 将本地 `OmniTTS` 请求代理至硅基流动 `FunAudioLLM/CosyVoice2-0.5B`（默认 `claire` 女声），**0 显存占用**，把全部显存留给数字人渲染。
   * 如需纯离线本地语音，也可使用自带的 `qwen3_tts_server.py`（基于 `Qwen3-TTS-0.6B`）。
3. **全自动暖场 + 优先级互动中控（`auto_host.py`）**
   * 无人发言时循环播报 `scripts.txt` 暖场话术（支持热修改）。
   * 暴露 `POST http://127.0.0.1:8795/api/danmaku`，按 **送礼感谢 (P1) > AI 评论回复 (P2) > 进场欢迎 (P3，3秒冷却) > 默认话术** 自动插队播报。
4. **双平台弹幕/进场/礼物实时采集**
   * **抖音**（`douyin_ws_bridge.py`）：自动读取本机抖音直播伴侣当前房间 ID 并建立 WebSocket 监听（进场、礼物、评论、关注、点赞）。
   * **微信视频号**（`wechat_bsk_read_bridge.py`）：通过 `bsk read` 读取视频号助手中控台评论与礼物。
5. **OBS 一键自动化接入（`setup_obs_stage.py`）**
   * 通过 `obs-websocket`（4455 端口）自动创建「小雅数字人直播」场景、挂载 `live_stage.html` 浏览器源并开启 `OBS Virtual Camera`。
6. **开播素材包（`直播素材/`）**
   * 内置 1080×1440 竖版封面、1280×720 横版封面及高点击率标题清单。

---

## 快速部署步骤

### 1. 准备运行环境
1. 安装 Python 3.12、FFmpeg、OBS Studio（开启 OBS 工具 → WebSocket 服务器设置）。
2. 创建虚拟环境并安装 PyTorch（RTX 50 系显卡需 `cu128`/`cu130`）及依赖：
   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
3. 将 `MuseTalk 1.5` 模型权重放入 `models/`（`musetalkV15/`、`sd-vae/`、`whisper/`、`face-parse-bisent/`）。

### 2. 配置密钥与话术
1. 复制 `llm_config.example.json` 为 `llm_config.json`，填入你的 API Key（如硅基流动 `sk-...`）：
   ```json
   {
     "base_url": "https://api.siliconflow.cn/v1",
     "api_key": "你的API_KEY",
     "model": "Qwen/Qwen2.5-7B-Instruct"
   }
   ```
2. 按需修改 `scripts.txt` 中的默认暖场话术。

### 3. 生成数字人底片并开播
1. 准备一段 10~20 秒端庄坐姿正面视频（建议 `960×540` 25fps），生成数字人形象：
   ```powershell
   .venv\Scripts\python.exe -m avatars.musetalk.genavatar --file data\avatars\your_video.mp4 --avatar_id host_blazer_540
   ```
2. 双击 **`启动-小雅数字人.cmd`** 启动语音代理、数字人服务、暖场中控与弹幕采集桥。
3. 双击 **`一键打开OBS虚拟摄像头.cmd`** 自动配置 OBS 并开启虚拟摄像头，在抖音直播伴侣 / 视频号直播助手中选择 **`OBS Virtual Camera`** 即可开播。
