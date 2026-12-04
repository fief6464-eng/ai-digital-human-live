"""Local FastAPI server wrapping Qwen3-TTS-0.6B (faster-qwen3-tts) for LiveTalking OmniTTS."""

import io
import threading
import numpy as np
import soundfile as sf
import torch
import uvicorn
from fastapi import FastAPI, Response
from pydantic import BaseModel
from faster_qwen3_tts import FasterQwen3TTS

_DEFAULT_LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "Qwen3-TTS-0.6B")
MODEL_DIR = os.environ.get(
    "QWEN3_TTS_MODEL",
    _DEFAULT_LOCAL if os.path.exists(_DEFAULT_LOCAL) else r"F:\AI\LiveHost\models\Qwen3-TTS-0.6B",
)
DEFAULT_INSTRUCT = (
    "用温柔磁性、深情款款、略带气声的深夜电台女主播声线说话，"
    "语调舒缓动听，咬字清晰柔和，富有情感温度与吸引力。"
)

app = FastAPI(title="Local Qwen3-TTS Server")
_lock = threading.Lock()
_model = None


class SpeechRequest(BaseModel):
    input: str
    voice: str = "serena"
    language: str = "Chinese"
    instructions: str = ""
    speed: float = 1.0
    response_format: str = "wav"


@app.on_event("startup")
def _load_model():
    global _model
    _model = FasterQwen3TTS.from_pretrained(MODEL_DIR, device="cuda", dtype=torch.bfloat16)
    _model.generate_custom_voice(
        "你好，欢迎来到我的直播间。",
        speaker="serena",
        language="Chinese",
        instruct=DEFAULT_INSTRUCT,
    )


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_DIR, "default_voice": "serena"}


@app.post("/v1/audio/speech")
def speech(req: SpeechRequest):
    speaker = (req.voice or "serena").lower()
    lang = "Chinese" if req.language in ("Auto", "", None) else req.language
    instruct = (req.instructions or "").strip() or DEFAULT_INSTRUCT
    with _lock:
        wavs, sr = _model.generate_custom_voice(
            req.input,
            speaker=speaker,
            language=lang,
            instruct=instruct,
            temperature=0.85,
        )
    audio = np.asarray(wavs[0], dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, audio, sr, format="WAV", subtype="PCM_16")
    return Response(content=buf.getvalue(), media_type="audio/wav")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8091, log_level="info")
