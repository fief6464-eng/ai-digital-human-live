"""Auto-host & Danmaku/Gift/Join interactive controller for LiveTalking.

Features:
1. Priority queue: Gift thanks > Danmaku reply (LLM or template) > Join welcome > Default scripts.txt loop.
2. Exposes POST http://127.0.0.1:8795/api/danmaku (compatible with cyber-xiaoya-danmaku / douyin_relay.py).
3. Automatically detects active LiveTalking session on 127.0.0.1:8010.
"""

import json
import os
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import requests

LIVETALKING_URL = "http://127.0.0.1:8010"
DANMAKU_PORT = int(os.environ.get("DANMAKU_PORT", "18795"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_FILE = os.path.join(BASE_DIR, "scripts.txt")
LLM_CONFIG_FILE = os.path.join(BASE_DIR, "llm_config.json")

DEFAULT_SYSTEM_PROMPT = (
    "你是一位温柔亲切、声音有磁性的真人女主播，正在抖音/视频号直播间陪大家聊天。"
    "回复要简短口语化（1到2句话，35字以内），自然有温度，不要用书面语和表情符号。"
)


def load_llm_config() -> tuple[str, str, str, str]:
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    model = os.environ.get("LLM_MODEL", "deepseek-chat").strip()
    sys_prompt = DEFAULT_SYSTEM_PROMPT
    if os.path.exists(LLM_CONFIG_FILE):
        try:
            with open(LLM_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            base_url = (cfg.get("base_url") or base_url).strip()
            api_key = (cfg.get("api_key") or api_key).strip()
            model = (cfg.get("model") or model).strip()
            sys_prompt = (cfg.get("system_prompt") or sys_prompt).strip()
        except Exception as e:
            print(f"[auto_host] llm_config.json read error: {e}", flush=True)
    return base_url, api_key, model, sys_prompt

PAUSE_SECONDS = 2.0
JOIN_COOLDOWN_S = 3.0

# PriorityQueue items: (priority, seq, text)  lower priority number = higher urgency
_pq: queue.PriorityQueue = queue.PriorityQueue()
_seq = 0
_seq_lock = threading.Lock()
_last_join_ts = 0.0


def enqueue_speech(priority: int, text: str):
    global _seq
    text = (text or "").strip()
    if not text:
        return
    with _seq_lock:
        _seq += 1
        _pq.put((priority, _seq, text))


def llm_reply(nick: str, content: str) -> str:
    base_url, api_key, model, sys_prompt = load_llm_config()
    if not base_url or not api_key:
        return f"看到{nick}说，{content}，谢谢你的留言呀，欢迎点个关注。"
    try:
        r = requests.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": f"观众「{nick}」发弹幕说：{content}"},
                ],
                "max_tokens": 80,
                "temperature": 0.7,
            },
            timeout=10,
        )
        reply = r.json()["choices"][0]["message"]["content"].strip()
        return reply or f"谢谢{nick}的留言呀。"
    except Exception as e:
        print(f"[auto_host] LLM error: {e}", flush=True)
        return f"看到{nick}的留言啦，谢谢你来直播间互动。"


class DanmakuHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok","port":8795}')
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        global _last_join_ts
        if self.path != "/api/danmaku":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            self.send_response(400)
            self.end_headers()
            return

        kind = (data.get("kind") or "").lower()
        nick = (data.get("nick") or "朋友").strip()
        content = (data.get("content") or "").strip()
        preformatted_text = (data.get("text") or "").strip()

        if kind == "gift":
            item = data.get("gift_item") or "礼物"
            num = data.get("gift_num") or 1
            msg = preformatted_text or f"哇，非常感谢{nick}送来的{num}个{item}，太破费啦，祝你天天开心。"
            enqueue_speech(1, msg)
        elif kind in ("join", "enter", "member", "follow"):
            now = time.time()
            if now - _last_join_ts >= JOIN_COOLDOWN_S:
                _last_join_ts = now
                msg = preformatted_text or f"欢迎{nick}来到直播间，进来坐坐，喜欢的话可以点个关注哦。"
                enqueue_speech(3, msg)
        elif content:
            reply = llm_reply(nick, content)
            enqueue_speech(2, reply)
        elif preformatted_text:
            enqueue_speech(2, preformatted_text)

        resp = json.dumps({"code": 0, "msg": "ok", "queued": True, "depth": _pq.qsize()}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format, *args):
        pass


def load_lines() -> list[str]:
    if not os.path.exists(SCRIPT_FILE):
        return []
    with open(SCRIPT_FILE, "r", encoding="utf-8") as f:
        return [
            line.strip()
            for line in f
            if line.strip() and not line.strip().startswith("#")
        ]


def get_active_sessions() -> list[dict]:
    try:
        r = requests.get(f"{LIVETALKING_URL}/api/admin/sessions", timeout=5)
        data = r.json()
        if data.get("code") == 0:
            return data.get("data", {}).get("sessions", [])
    except Exception:
        pass
    return []


def speak(sessionid: str, text: str) -> bool:
    try:
        r = requests.post(
            f"{LIVETALKING_URL}/human",
            json={
                "sessionid": sessionid,
                "text": text,
                "type": "echo",
                "interrupt": False,
            },
            timeout=10,
        )
        return r.json().get("code") == 0
    except Exception as e:
        print(f"[auto_host] /human error: {e}", flush=True)
        return False


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", DANMAKU_PORT), DanmakuHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"[auto_host] Danmaku API listening on http://127.0.0.1:{DANMAKU_PORT}/api/danmaku", flush=True)
    print("[auto_host] Waiting for browser/OBS to connect to live_stage.html...", flush=True)

    idx = 0
    last_spoken_at = 0.0

    while True:
        sessions = get_active_sessions()
        if not sessions:
            time.sleep(2.0)
            continue

        s = sessions[-1]
        sid = s["sessionid"]
        if s.get("speaking", False):
            last_spoken_at = time.time()
            time.sleep(0.8)
            continue

        if time.time() - last_spoken_at < PAUSE_SECONDS:
            time.sleep(0.5)
            continue

        if not _pq.empty():
            _, _, text = _pq.get_nowait()
        else:
            lines = load_lines()
            if not lines:
                time.sleep(3.0)
                continue
            text = lines[idx % len(lines)]
            idx += 1

        print(f"[auto_host] -> session={sid[:8]}: {text}", flush=True)
        if speak(sid, text):
            last_spoken_at = time.time()
            time.sleep(3.0)
        else:
            time.sleep(2.0)


if __name__ == "__main__":
    main()
