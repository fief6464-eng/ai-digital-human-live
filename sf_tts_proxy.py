"""Zero-GPU local TTS proxy for LiveTalking OmniTTS -> SiliconFlow CosyVoice2-0.5B."""

import json
import os
import requests
import uvicorn
from fastapi import FastAPI, Response
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LLM_CFG_FILE = os.path.join(BASE_DIR, "llm_config.json")
SF_TTS_URL = "https://api.siliconflow.cn/v1/audio/speech"

app = FastAPI(title="Zero-GPU SiliconFlow CosyVoice2 Proxy")


class SpeechRequest(BaseModel):
    input: str
    voice: str = "claire"
    language: str = "Chinese"
    speed: float = 1.0
    response_format: str = "wav"


def get_api_key() -> str:
    if os.path.exists(LLM_CFG_FILE):
        try:
            with open(LLM_CFG_FILE, "r", encoding="utf-8") as f:
                return (json.load(f).get("api_key") or "").strip()
        except Exception:
            pass
    return os.environ.get("SILICONFLOW_API_KEY", "").strip()


@app.get("/health")
def health():
    return {"status": "ok", "backend": "siliconflow-cosyvoice2", "vram_mb": 0}


@app.post("/v1/audio/speech")
def speech(req: SpeechRequest):
    key = get_api_key()
    v = (req.voice or "claire").strip()
    if ":" not in v:
        v = f"FunAudioLLM/CosyVoice2-0.5B:{v}"
    r = requests.post(
        SF_TTS_URL,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": "FunAudioLLM/CosyVoice2-0.5B",
            "input": req.input,
            "voice": v,
            "response_format": "wav",
            "speed": req.speed or 1.0,
        },
        timeout=30,
    )
    r.raise_for_status()
    return Response(content=r.content, media_type="audio/wav")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8091, log_level="info")
