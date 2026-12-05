"""WeChat Channels (视频号) live console reader using `bsk read` (no evaluate).

Opens https://channels.weixin.qq.com/platform/live/liveBuild in Edge (dc88c362)
background session (--no-focus) and polls `.live-message-item` via `bsk read`,
forwarding new comments, gifts, and joins to http://127.0.0.1:8795/api/danmaku.
"""

import argparse
import json
import os
import re
import subprocess
import time
from collections import deque
import requests

BSK_EXE = os.path.expanduser(r"~\.local\bin\bsk.exe")
if not os.path.exists(BSK_EXE):
    BSK_EXE = "bsk"

CONSOLE_URL = "https://channels.weixin.qq.com/platform/live/liveBuild"
API_URL = f"http://127.0.0.1:{os.environ.get('DANMAKU_PORT', '18795')}/api/danmaku"
FIELDS_JSON = json.dumps([
    {"key": "nick", "selector": ".message-username-desc", "read": "text"},
    {"key": "content", "selector": ".message-content", "read": "text"},
    {"key": "badge", "selector": ".finder-ui-live-plain-badge__name-text", "read": "text"},
])


def bsk(*args):
    env = dict(os.environ, BSK_AUTO_START="0")
    res = subprocess.run(
        [BSK_EXE, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        env=env,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if res.returncode != 0:
        return {"error": res.stderr.strip() or res.stdout.strip()}
    try:
        return json.loads(res.stdout)
    except Exception:
        return {"raw": res.stdout}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="dc88c362")
    args = ap.parse_args()

    seen = deque(maxlen=500)
    seeded = False
    sid = None

    try:
        r = bsk("session", "start", "--browser", args.browser, "--no-focus", "--json")
        sid = r.get("session_id") or r.get("session", {}).get("session_id")
        if not sid:
            print(f"[wechat_bsk] Failed to start bsk session: {r}", flush=True)
            return
        print(f"[wechat_bsk] Session={sid}, opening {CONSOLE_URL}...", flush=True)
        bsk("navigate", CONSOLE_URL, "--session", sid, "--json")
        time.sleep(4.0)

        while True:
            rd = bsk(
                "read",
                "--session",
                sid,
                "--selector",
                ".live-message-item",
                "--fields-json",
                FIELDS_JSON,
                "--json",
            )
            items = rd.get("items") or rd.get("data", {}).get("items") or []
            if items:
                for it in items:
                    vals = it.get("fields") or it
                    nick = re.sub(r"[:：]\s*$", "", (vals.get("nick") or "").strip())
                    content = (vals.get("content") or "").strip()
                    badge = (vals.get("badge") or "").strip()
                    if badge in ("通知", "系统", "公告", "主题") or not nick:
                        continue
                    sig = f"{nick}|{content}"
                    if sig in seen:
                        continue
                    seen.append(sig)
                    if not seeded:
                        continue

                    if content in ("进入了直播间", "加入了直播间", "来了"):
                        evt = {"kind": "join", "nick": nick, "platform": "wechat"}
                    elif "送出了" in content:
                        evt = {"kind": "gift", "nick": nick, "gift_item": content.replace("送出了", "").strip(), "gift_num": 1, "platform": "wechat"}
                    elif content:
                        evt = {"kind": "chat", "nick": nick, "content": content, "platform": "wechat"}
                    else:
                        continue
                    print(f"[视频号] {evt}", flush=True)
                    try:
                        requests.post(API_URL, json=evt, timeout=3)
                    except Exception as e:
                        print(f"[wechat_bsk] post error: {e}", flush=True)
                seeded = True
            time.sleep(1.5)
    finally:
        if sid:
            bsk("session", "stop", sid, "--json")


if __name__ == "__main__":
    main()
