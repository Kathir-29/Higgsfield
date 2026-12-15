"""VideoRouter (https://videorouter.sh), the default provider. Uses its public `/v1` API."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import time
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import httpx

from .base import Output, Provider, ProviderError, VideoStatus

BASE = os.environ.get("VIDEOROUTER_BASE_URL", "https://videorouter.sh").rstrip("/").removesuffix("/v1")
MODELS = Path(__file__).with_name("videorouter_models.json")
AUDIO = Path(__file__).with_name("videorouter_audio.json")
TIMEOUT = httpx.Timeout(320.0, connect=15.0)     # an image can take several minutes


def _message(data: object, status: int) -> str:
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        error = error.get("message")
    return str(error) if error else f"VideoRouter returned HTTP {status}"


def _absolute(url: str) -> str:
    return BASE + url if url.startswith("/") else url


def _outputs(data: dict) -> list[Output]:
    out = []
    for entry in data.get("data") or []:
        if entry.get("url"):
            out.append(Output(url=_absolute(entry["url"])))
        elif entry.get("b64_json"):
            out.append(Output(content=base64.b64decode(entry["b64_json"]), content_type=entry.get("media_type") or "image/png"))
    return out


def _quote_body(query: dict) -> dict:
    """The request to quote, from the page's query string."""
    def number(name: str):
        try:
            return float(query.get(name) or 0) or None
        except ValueError:
            return None

    def yes(name: str) -> bool:
        return query.get(name) in ("1", "true")

    model = query.get("model")
    if yes("lipsync"):
        body = {"type": "lipsync", "model": model, "audio_secs": number("audio_secs"), "resolution": query.get("resolution")}
    elif query.get("kind") == "audio":   # per-second audio rows (Language Swap's dubbing)
        body = {"type": "speech", "model": model, "duration": number("audio_secs")}
    elif query.get("kind") == "image" and yes("upscale"):   # an image upscaler is billed on the output pixels
        body = {"type": "image", "model": model, "input_width": number("in_w"), "input_height": number("in_h"),
                "scale_factor": number("scale")}
    elif query.get("kind") == "image":
        body = {"type": "image", "model": model, "n": number("n"), "aspect_ratio": query.get("aspect_ratio"),
                "resolution": query.get("img_resolution"), "quality": query.get("img_quality"),
                "size": query.get("img_size")}
    elif yes("upscale"):
        body = {"type": "video", "model": model, "input_video_secs": number("in_secs"), "input_width": number("in_w"),
                "input_height": number("in_h"), "input_fps": number("in_fps")}
    elif yes("motion"):
        body = {"type": "video", "model": model, "input_video_url": "https://example.com/clip.mp4",
                "input_video_secs": number("in_secs"), "resolution": query.get("resolution"),
                "aspect_ratio": query.get("aspect_ratio")}   # a reframe is quoted per ratio
    else:
        body = {"type": "video", "model": model, "aspect_ratio": query.get("aspect_ratio"),
                "duration_secs": number("duration_secs"), "resolution": query.get("resolution"),
                "task_type": query.get("task_type"), "auto_upscale": yes("auto_upscale") or None,
                "draft": yes("draft") or None,
                "generate_audio": False if query.get("generate_audio") == "false" else None,
                "reference_video_secs": number("ref_video_secs")}
    return {k: v for k, v in body.items() if v not in (None, "")}


def _quote(data: dict) -> dict:
    total = data.get("estimated_cost_usd")
    if not isinstance(total, (int, float)):
        return {"available": False}
    return {"available": True, "total": total, "max_total": data.get("max_cost_usd")}


class VideoRouter(Provider):
    id = "videorouter"
    name = "VideoRouter"
    key_env = "VIDEOROUTER_API_KEY"
    key_url = "https://videorouter.sh/api-keys"
    key_placeholder = "llmr_sk_..."
    transcribe_models = ["openai/whisper-large-v3-turbo", "whisper-1"]
    chat_models = ["google/gemini-3.8-flash", "zhipu-ai/GLM-5.3-Flash"]

    def __init__(self) -> None:
        self._models = json.loads(MODELS.read_text())
        self._audio = json.loads(AUDIO.read_text())
        changer = self._audio["voice_changer"]
        changer["voices"] = [{**v, "avatar_url": _absolute(v["avatar_url"]), "preview_url": _absolute(v["preview_url"])}
                             for v in changer["voices"]]

    def catalog(self, kind: str) -> list[dict]:
        return self._models["image" if kind == "image" else "video"]

    def tool_models(self, tool: str) -> list[dict]:
        return self._models["tools"].get(tool, [])

    def options(self) -> dict:
        return self._models["task_pin_caps"]

    async def _call(self, key: str, method: str, path: str, **kwargs) -> tuple[int, dict]:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.request(method, BASE + path, headers={"Authorization": f"Bearer {key}"}, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach VideoRouter") from exc
        try:
            data = response.json()
        except ValueError:
            data = {}
        return response.status_code, data

    async def _ok(self, key: str, method: str, path: str, **kwargs) -> dict:
        status, data = await self._call(key, method, path, **kwargs)
        if status >= 400:
            raise ProviderError(_message(data, status), status)
        return data

    async def check_key(self, key: str) -> None:
        status, data = await self._call(key, "GET", "/v1/models")
        if status == 401:
            raise ProviderError("VideoRouter did not accept this key.", 401)
        if status >= 400:
            raise ProviderError(_message(data, status), status)

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        status, data = await self._call(key, "POST", "/v1/images", json=body)
        job = data.get("id") if status == 202 else None   # a slow image comes back as a job to poll
        deadline = time.monotonic() + 15 * 60
        while job and status == 202 and time.monotonic() < deadline:
            await asyncio.sleep(5)
            status, data = await self._call(key, "GET", f"/v1/images/{quote(job, safe='')}")
        if status >= 400:
            raise ProviderError(_message(data, status), status)
        outputs = _outputs(data)
        if not outputs:
            raise ProviderError("No image was returned")
        return outputs

    async def start_video(self, key: str, body: dict) -> str:
        data = await self._ok(key, "POST", "/v1/videos", json=body)
        if not data.get("id"):
            raise ProviderError(_message(data, 502))
        return data["id"]

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        status, data = await self._call(key, "GET", f"/v1/videos/{quote(job_id, safe='')}")
        extra = {k: data[k] for k in ("draft", "final_id") if k in data}
        if data.get("status") in ("completed", "succeeded"):
            return VideoStatus("done", _outputs(data), extra=extra)
        if data.get("status") == "failed" or status in (404, 410):
            return VideoStatus("failed", error=_message(data, status))
        if status >= 400:
            raise ProviderError(_message(data, status), status)
        return VideoStatus("pending", extra=extra)

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        data = await self._ok(key, "POST", "/v1/uploads", files={"file": (path.name, path.read_bytes(), content_type)})
        return _absolute(data["url"])

    # ── audio ────────────────────────────────────────────────────────────────────────────
    def audio(self) -> dict:
        return self._audio

    async def _audio_reply(self, key: str, path: str, **kwargs) -> tuple[Output, Optional[float]]:
        """An endpoint that answers with the audio itself."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(900.0, connect=15.0)) as client:
                response = await client.post(BASE + path, headers={"Authorization": f"Bearer {key}"}, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach VideoRouter") from exc
        content_type = response.headers.get("content-type", "").split(";")[0]
        if response.status_code >= 400 or content_type.endswith("json"):
            try:
                data = response.json()
            except ValueError:
                data = {}
            raise ProviderError(_message(data, response.status_code), response.status_code)
        cost = response.headers.get("x-llmrouter-cost-usd")
        return Output(content=response.content, content_type=content_type or "audio/mpeg"), float(cost) if cost else None

    async def speech(self, key: str, model: str, voice: str, text: str) -> Output:
        output, _ = await self._audio_reply(key, "/v1/audio/speech", json={"model": model, "voice": voice, "input": text})
        return output

    async def dub(self, key: str, body: dict) -> list[dict]:
        """One call that answers when the dub is done (a few minutes for a long clip)."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(1800.0, connect=15.0)) as client:
                response = await client.post(BASE + "/v1/audio/speech", headers={"Authorization": f"Bearer {key}"},
                                             json=body)
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach VideoRouter") from exc
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code >= 400:
            raise ProviderError(_message(data, response.status_code), response.status_code)
        return [{"type": f.get("type"), "url": _absolute(f["url"]), "name": f.get("name"),
                 "content_type": f.get("content_type")} for f in data.get("data", []) if f.get("url")]

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str) -> dict:
        return await self._ok(key, "POST", "/v1/audio/transcriptions", files={"file": (filename, audio, "audio/mpeg")},
                              data={"model": model, "response_format": "verbose_json"})

    async def music(self, key: str, body: dict) -> tuple[Output, Optional[float]]:
        return await self._audio_reply(key, "/v1/audio/music", json=body)

    async def clone_voice(self, key: str, sample: Path, content_type: str, name: str) -> tuple[str, str]:
        url = await self.publish_file(key, sample, content_type)
        data = await self._ok(key, "POST", "/v1/audio/voices",
                              json={"model": self._audio["clone"]["model"], "sample_url": url, "name": name})
        if not data.get("voice_id") or not data.get("model"):
            raise ProviderError(_message(data, 502))
        return data["voice_id"], data["model"]

    async def change_voice(self, key: str, content: bytes, filename: str, content_type: str, voice: str,
                           model: str) -> tuple[Output, Optional[float]]:
        return await self._audio_reply(key, "/v1/audio/voice-changer", data={"voice": voice, "model": model},
                                       files={"file": (filename, content, content_type)})

    def live_voice(self, key: str, query: str) -> tuple[str, dict]:
        url = BASE.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        return f"{url}/v1/audio/voice-changer/realtime?{query}", {"Authorization": f"Bearer {key}"}

    async def estimate(self, key: str, query: dict) -> dict:
        _, data = await self._call(key, "POST", "/v1/pricing/estimate", json=_quote_body(query))
        return _quote(data)

    def estimate_now(self, key: str, query: dict) -> dict:
        if not key:
            return {"available": False}
        try:
            response = httpx.post(BASE + "/v1/pricing/estimate", headers={"Authorization": f"Bearer {key}"},
                                  json=_quote_body(query), timeout=20)
            return _quote(response.json())
        except (httpx.HTTPError, ValueError):
            return {"available": False}

    # ── AI Agent and studios ─────────────────────────────────────────────────────────────
    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        return await self._call(key, "POST", "/v1/chat/completions", json=body)

    async def lipsync(self, key: str, body: dict) -> str:
        data = await self._ok(key, "POST", "/v1/lipsync", json=body)
        if not data.get("id"):
            raise ProviderError(_message(data, 502))
        return data["id"]

    async def lipsync_status(self, key: str, job_id: str) -> VideoStatus:
        return await self._job_status(key, f"/v1/lipsync/{quote(job_id, safe='')}")

    async def face_swap(self, key: str, body: dict) -> str:
        data = await self._ok(key, "POST", "/v1/face-swap", json=body)
        if not data.get("id"):
            raise ProviderError(_message(data, 502))
        return data["id"]

    async def face_swap_status(self, key: str, job_id: str) -> VideoStatus:
        return await self._job_status(key, f"/v1/face-swap/{quote(job_id, safe='')}")

    async def _job_status(self, key: str, path: str) -> VideoStatus:
        status, data = await self._call(key, "GET", path)
        if data.get("status") in ("completed", "succeeded"):
            return VideoStatus("done", _outputs(data))
        if data.get("status") == "failed" or status in (404, 410):
            return VideoStatus("failed", error=_message(data, status))
        if status >= 400:
            raise ProviderError(_message(data, status), status)
        return VideoStatus("pending")

    def video_caps(self, slug: str) -> dict:
        return {**self._models["no_caps"], **self._models["caps"].get(slug, {})}

provider = VideoRouter()
