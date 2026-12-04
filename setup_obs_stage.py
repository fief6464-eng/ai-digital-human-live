"""Connects to OBS Studio via obs-websocket v5 (port 4455), sets up the
'小雅数字人直播' scene with a Browser Source for live_stage.html, and
starts the OBS Virtual Camera.
"""

import asyncio
import base64
import hashlib
import json
import websockets

WS_URL = "ws://127.0.0.1:4455"
PASSWORD = "<REDACTED>"  # read dynamically from obs-websocket config below
SCENE_NAME = "小雅数字人直播"
SOURCE_NAME = "小雅数字人画面"
STAGE_URL = "http://127.0.0.1:8010/live_stage.html"


def load_obs_ws_config():
    import os
    cfg_path = os.path.join(
        os.environ["APPDATA"], "obs-studio", "plugin_config", "obs-websocket", "config.json"
    )
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return f"ws://127.0.0.1:{cfg.get('server_port', 4455)}", cfg.get("server_password", "")


def compute_auth(password: str, salt: str, challenge: str) -> str:
    secret = base64.b64encode(
        hashlib.sha256((password + salt).encode("utf-8")).digest()
    ).decode("ascii")
    return base64.b64encode(
        hashlib.sha256((secret + challenge).encode("utf-8")).digest()
    ).decode("ascii")


async def obs_request(ws, req_id: str, req_type: str, req_data: dict | None = None):
    payload = {
        "op": 6,
        "d": {"requestType": req_type, "requestId": req_id},
    }
    if req_data:
        payload["d"]["requestData"] = req_data
    await ws.send(json.dumps(payload))
    while True:
        msg = json.loads(await ws.recv())
        if msg.get("op") == 7 and msg["d"].get("requestId") == req_id:
            return msg["d"]


async def main():
    url, password = load_obs_ws_config()
    async with websockets.connect(url) as ws:
        hello = json.loads(await ws.recv())
        auth_info = hello["d"].get("authentication")
        identify = {"op": 1, "d": {"rpcVersion": 1}}
        if auth_info:
            identify["d"]["authentication"] = compute_auth(
                password, auth_info["salt"], auth_info["challenge"]
            )
        await ws.send(json.dumps(identify))
        identified = json.loads(await ws.recv())
        assert identified.get("op") == 2, f"Auth failed: {identified}"

        scenes = await obs_request(ws, "1", "GetSceneList")
        names = [s["sceneName"] for s in scenes.get("responseData", {}).get("scenes", [])]
        if SCENE_NAME not in names:
            await obs_request(ws, "2", "CreateScene", {"sceneName": SCENE_NAME})
        await obs_request(ws, "3", "SetCurrentProgramScene", {"sceneName": SCENE_NAME})

        items = await obs_request(ws, "4", "GetSceneItemList", {"sceneName": SCENE_NAME})
        existing = [i for i in items.get("responseData", {}).get("sceneItems", []) if i["sourceName"] == SOURCE_NAME]

        settings = {
            "url": STAGE_URL,
            "width": 1280,
            "height": 720,
            "reroute_audio": True,
        }
        if not existing:
            r = await obs_request(ws, "5", "CreateInput", {
                "sceneName": SCENE_NAME,
                "inputName": SOURCE_NAME,
                "inputKind": "browser_source",
                "inputSettings": settings,
                "sceneItemEnabled": True,
            })
            print("CreateInput:", r["requestStatus"])
        else:
            r = await obs_request(ws, "5b", "SetInputSettings", {
                "inputName": SOURCE_NAME,
                "inputSettings": settings,
                "overlay": True,
            })
            print("SetInputSettings:", r["requestStatus"])

        # Start Virtual Camera
        vc = await obs_request(ws, "6", "GetVirtualCamStatus")
        if not vc.get("responseData", {}).get("outputActive", False):
            r_vc = await obs_request(ws, "7", "StartVirtualCam")
            print("StartVirtualCam:", r_vc["requestStatus"])
        else:
            print("VirtualCam already active")


if __name__ == "__main__":
    asyncio.run(main())
