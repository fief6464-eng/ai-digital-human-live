"""Auto-detecting Douyin WebSocket bridge -> auto_host (:8795).

Automatically reads the active Douyin Live Companion room_id_str from
%APPDATA%/webcast_mate/WBStore/roomStore.json (or --room_id override) and
forwards live Member (进场), Gift (送礼), Chat (评论), Social (关注), and Like (点赞)
events straight to http://127.0.0.1:8795/api/danmaku.
"""

import argparse
import json
import os
import sys
import time
import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FETCHER_DIR = os.path.join(BASE_DIR, "third_party", "DouyinLiveWebFetcher")
os.chdir(FETCHER_DIR)
sys.path.insert(0, FETCHER_DIR)

from liveMan import DouyinLiveWebFetcher  # noqa: E402
from protobuf.douyin import (  # noqa: E402
    ChatMessage,
    GiftMessage,
    LikeMessage,
    MemberMessage,
    SocialMessage,
)

API_URL = f"http://127.0.0.1:{os.environ.get('DANMAKU_PORT', '18795')}/api/danmaku"
ROOM_STORE = os.path.join(
    os.environ.get("APPDATA", ""), "webcast_mate", "WBStore", "roomStore.json"
)


def detect_active_room_id() -> tuple[str, str]:
    if os.path.exists(ROOM_STORE):
        try:
            with open(ROOM_STORE, "r", encoding="utf-8") as f:
                data = json.load(f)
            cur = data.get("roomStore", {}).get("liveStatusData", {}).get("currentRoomData", {})
            rid = str(cur.get("id_str") or cur.get("id") or "").strip()
            title = str(cur.get("title") or "")
            if rid and rid != "0":
                return rid, title
        except Exception as e:
            print(f"[douyin_ws] roomStore read error: {e}", flush=True)
    return "", ""


def post_event(payload: dict):
    try:
        requests.post(API_URL, json=payload, timeout=3)
    except Exception as e:
        print(f"[douyin_ws] post error: {e}", flush=True)


class LiveBridgeFetcher(DouyinLiveWebFetcher):
    def __init__(self, room_id_str: str):
        super().__init__(live_id="1")
        self._DouyinLiveWebFetcher__room_id = room_id_str
        self._last_like_ts = 0.0

    @property
    def room_id(self):
        return self._DouyinLiveWebFetcher__room_id

    def _wsOnClose(self, ws, *args):
        print("[douyin_ws] WebSocket connection closed.", flush=True)

    def _parseChatMsg(self, payload):
        msg = ChatMessage().parse(payload)
        nick = msg.user.nick_name
        content = msg.content
        print(f"[抖音-评论] {nick}: {content}", flush=True)
        post_event({"kind": "chat", "nick": nick, "content": content, "platform": "douyin"})

    def _parseGiftMsg(self, payload):
        msg = GiftMessage().parse(payload)
        nick = msg.user.nick_name
        gift_name = msg.gift.name
        cnt = msg.combo_count or 1
        print(f"[抖音-礼物] {nick} 送出 {gift_name} x{cnt}", flush=True)
        post_event({"kind": "gift", "nick": nick, "gift_item": gift_name, "gift_num": int(cnt), "platform": "douyin"})

    def _parseMemberMsg(self, payload):
        msg = MemberMessage().parse(payload)
        nick = msg.user.nick_name
        print(f"[抖音-进场] {nick} 进入直播间", flush=True)
        post_event({"kind": "join", "nick": nick, "platform": "douyin"})

    def _parseSocialMsg(self, payload):
        msg = SocialMessage().parse(payload)
        nick = msg.user.nick_name
        print(f"[抖音-关注] {nick} 关注了主播", flush=True)
        post_event({"kind": "follow", "nick": nick, "text": f"感谢{nick}点亮关注，祝你天天开心呀。", "platform": "douyin"})

    def _parseLikeMsg(self, payload):
        msg = LikeMessage().parse(payload)
        nick = msg.user.nick_name
        now = time.time()
        if now - self._last_like_ts >= 20.0:
            self._last_like_ts = now
            print(f"[抖音-点赞] {nick} 点赞", flush=True)
            post_event({"kind": "join", "nick": nick, "text": f"谢谢{nick}给直播间点的赞呀。", "platform": "douyin"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--room_id", default="")
    args = ap.parse_args()

    while True:
        rid = args.room_id.strip()
        title = ""
        if not rid:
            rid, title = detect_active_room_id()
        if not rid:
            print("[douyin_ws] Waiting for Douyin Live Companion room...", flush=True)
            time.sleep(5.0)
            continue

        try:
            print(f"[douyin_ws] Connecting to 幽白聊AI live room_id={rid} ({title})...", flush=True)
            fetcher = LiveBridgeFetcher(rid)
            fetcher.start()
        except Exception as e:
            print(f"[douyin_ws] Error: {e}", flush=True)
        time.sleep(4.0)


if __name__ == "__main__":
    main()
