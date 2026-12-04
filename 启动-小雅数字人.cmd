@echo off
cd /d "%~dp0"
set PY=%~dp0.venv\Scripts\python.exe

start "SF-TTS-Proxy" /min "%PY%" sf_tts_proxy.py
timeout /t 3 /nobreak >nul
start "LiveTalking-Server" /min "%PY%" app.py --model musetalk --avatar_id host_blazer_540 --batch_size 16 --tts omnitts --TTS_SERVER http://127.0.0.1:8091 --REF_FILE claire --transport webrtc --listenport 8010
timeout /t 15 /nobreak >nul
start "AutoHost-Loop" /min "%PY%" auto_host.py
start "Douyin-Bridge" /min "%PY%" -u douyin_ws_bridge.py
start "WeChat-Bridge" /min "%PY%" -u wechat_bsk_read_bridge.py
start "" http://127.0.0.1:8010/live_stage.html
