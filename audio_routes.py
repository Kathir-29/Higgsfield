"""Audio: text to speech, cloned voices, voice changer (recorded and live), music."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode, urlparse

from fastapi import APIRouter, Form, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

import library
import songs
from common import current, error, json_body, need_key, provider_and_key
from providers import ProviderError
from saving import keep

router = APIRouter()
log = logging.getLogger("open-higgsfield")
MAX_AUDIO_BYTES = 25 * 1024 * 1024


async def read_audio(file: UploadFile) -> tuple[bytes, str, str]:
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type not in library.EXTENSIONS:
        content_type = library.TYPES.get(Path(file.filename or "").suffix.lstrip(".").lower(), content_type)
    if content_type.split("/")[0] not in ("audio", "video") or content_type not in library.EXTENSIONS:
        raise ProviderError("Add an audio file (wav, mp3, m4a, flac, ogg or webm).", 400)
    content = await file.read(MAX_AUDIO_BYTES + 1)
    if len(content) > MAX_AUDIO_BYTES:
        raise ProviderError("Audio files can be at most 25 MB.", 400)
    return content, content_type, file.filename or f"recording.{library.EXTENSIONS[content_type]}"


# ── text to speech and cloned voices ─────────────────────────────────────────────────────
@router.get("/studio/api/pet-lipsync/options")
async def speech_options(request: Request):
    provider, _ = current(request)
    cloned = [{"id": f"cloned:{v['id']}", "label": v["name"], "model": v["model"], "voice": v["voice"], "source": "mine",
               "preview_url": v["sample_url"]} for v in library.list_voices(provider.id)]
    preset = [{**v, "source": "public", "preview_url": None} for v in provider.audio().get("speech_voices", [])]
    return {"voices": preset + cloned, "song_styles": [{"id": s["id"], "label": s["label"]} for s in songs.STYLES],
            "photo_presets": [], "avatar_photo_presets": []}


@router.post("/studio/api/pet-lipsync/song")
async def lipsync_song(request: Request):
    provider, key = need_key(request)
    style_id = (await json_body(request)).get("style_id")
    style = next((s for s in songs.STYLES if s["id"] == style_id), None)
    if not style:
        raise ProviderError("Pick a song style.", 400)
    output, _ = await provider.music(key, {"model": songs.MODEL, "prompt": style["prompt"]})
    full = await keep(output, "mp3")
    path = library.file_path(full)
    if not path:
        raise ProviderError("The song could not be downloaded. Try again.")
    return {"url": library.save_file(await songs.trim(path.read_bytes()), "audio/mpeg")}


@router.post("/studio/api/pet-lipsync/tts")
async def text_to_speech(request: Request):
    provider, key = need_key(request)
    body = await json_body(request)
    text, model, voice = (str(body.get(k) or "").strip() for k in ("text", "model", "voice"))
    if not (text and model and voice):
        raise ProviderError("Type a script and pick a voice.", 400)
    creation = library.add_creation(provider=provider.id, mode="audio_speech", body={"model": model, "prompt": text},
                                    params={"voice": voice}, tool="speech", running=True)
    try:
        url = await keep(await provider.speech(key, model, voice, text), "mp3")
    except ProviderError as exc:
        library.finish_creation(creation, error=exc.message, status=exc.status)
        raise
    except Exception:
        library.finish_creation(creation, error="Generation failed")
        raise
    library.finish_creation(creation, media=[url])
    return {"url": url}


@router.get("/studio/api/speech/history")
async def speech_history(limit: int = 15, offset: int = 0):
    rows = library.list_creations(limit=max(1, min(limit, 50)), offset=max(0, offset), modes=("audio_speech",))
    return {"items": [{"trace_id": r["id"], "text": r["prompt"], "url": r["media"][0] if r["media"] else None,
                       "running": bool(r["running"])} for r in rows if r["running"] or r["media"]]}


@router.get("/studio/api/voices/clone-price")
async def clone_price(request: Request):
    return {"usd": current(request)[0].audio().get("clone", {}).get("price_usd")}


@router.post("/studio/api/voices/upload")
async def upload_sample(file: UploadFile):
    content, content_type, _ = await read_audio(file)
    return {"key": library.save_file(content, content_type)}


@router.post("/studio/api/voices")
async def create_voice(request: Request):
    provider, key = need_key(request)
    body = await json_body(request)
    name = str(body.get("name") or "").strip()[:100]
    sample = str(body.get("sample_key") or "")
    path = library.file_path(sample) if sample.startswith("/files/") else None
    if not name or not path:
        raise ProviderError("Record or upload a voice sample first.", 400)
    voice, model = await provider.clone_voice(key, path, library.content_type_of(path), name)
    return {"id": library.add_voice(provider.id, name, voice, model, sample), "name": name}


@router.get("/studio/api/voices")
async def list_voices(request: Request):
    provider, _ = current(request)
    return {"voices": [{"id": v["id"], "name": v["name"], "is_preset": False, "sample_url": v["sample_url"],
                        "ref_audio_url": v["sample_url"], "usable": True} for v in library.list_voices(provider.id)]}


@router.delete("/studio/api/voices/{voice_id}")
async def delete_voice(voice_id: int):
    library.delete_voice(voice_id)
    return {"ok": True}


# ── voice changer ────────────────────────────────────────────────────────────────────────
@router.get("/studio/api/voice-changer/options")
async def changer_options(request: Request):
    changer = current(request)[0].audio().get("voice_changer")
    if not changer:
        return error(400, "This provider has no voice changer.")
    return {**changer, "avatars": [], "max_custom_voices": 0, "share_review": False}


@router.post("/studio/api/voice-changer/convert")
async def change_voice(request: Request, file: UploadFile, voice: str = Form(...), model: str = Form(...)):
    provider, key = need_key(request)
    content, content_type, filename = await read_audio(file)
    output, cost = await provider.change_voice(key, content, filename, content_type, voice, model)
    url = await keep(output, "mp3")
    creation = library.add_creation(provider=provider.id, mode="audio_voice_change",
                                    body={"model": model, "prompt": filename}, params={"voice": voice, "cost_usd": cost},
                                    tool="voice_change")
    library.finish_creation(creation, media=[url])
    headers = {"x-llmrouter-cost-usd": str(cost)} if cost is not None else {}
    return Response(content=output.content, media_type=output.content_type, headers=headers)


@router.get("/studio/api/voice-changer/history")
async def changer_history(request: Request, limit: int = 10):
    voices = {v["id"]: v["name"] for v in current(request)[0].audio().get("voice_changer", {}).get("voices", [])}
    rows = library.finished_creations(("audio_voice_change",), limit=min(max(limit, 1), 50), offset=0)
    return {"items": [{"url": r["media"][0], "cost_usd": (r["params"] or {}).get("cost_usd"),
                       "voice": voices.get((r["params"] or {}).get("voice"), "Voice")} for r in rows if r["media"]]}


@router.websocket("/studio/api/voice-changer/live")
async def live_voice(ws: WebSocket):
    """Passes the microphone to the provider's real-time voice changer and its audio back, adding the key."""
    await ws.accept()
    host = ws.headers.get("host", "")
    if urlparse(ws.headers.get("origin") or "").netloc != host:   # no other website may open a billed session
        return await ws.close(code=4403, reason="cross-site connection refused")
    provider, key = provider_and_key(ws.cookies)
    if not key:
        return await ws.close(code=4401, reason="Add your API key first.")
    query = urlencode({k: v for k, v in ws.query_params.items() if k in ("voice", "model", "max_segment_ms")})
    try:
        url, headers = provider.live_voice(key, query)
        upstream = await connect(url, additional_headers=headers, max_size=None, open_timeout=20)
    except (ProviderError, OSError, InvalidHandshake, TimeoutError, asyncio.TimeoutError):
        return await ws.close(code=4503, reason="Could not reach the voice changer.")

    async def to_provider():
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                return
            await upstream.send(message["bytes"] if message.get("bytes") is not None else message["text"])

    async def to_page():
        async for message in upstream:
            await (ws.send_bytes(message) if isinstance(message, bytes) else ws.send_text(message))

    tasks = [asyncio.create_task(to_provider()), asyncio.create_task(to_page())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (ConnectionClosed, WebSocketDisconnect, RuntimeError):
        pass
    finally:
        for task in tasks:
            task.cancel()
        code, reason = upstream.close_code, upstream.close_reason
        await upstream.close()
        try:   # the page shows why the provider ended the session
            await ws.close(code=code if code and 4000 <= code < 5000 else 1000, reason=(reason or "")[:120])
        except RuntimeError:
            pass


# ── music ────────────────────────────────────────────────────────────────────────────────
_jobs: dict[str, dict] = {}


def _music_meta(provider, model: str) -> Optional[dict]:
    return next((m for m in provider.audio().get("music", {}).get("models", []) if m["id"] == model), None)


def _music_request(raw: dict, meta: dict) -> dict:
    """The form, reduced to what this model takes."""
    def text(name: str, limit: int) -> str:
        value = raw.get(name)
        return value.strip()[:limit] if isinstance(value, str) else ""

    instrumental = bool(raw.get("instrumental")) and bool(meta.get("instrumental"))
    prompt, lyrics = text("prompt", 2000), text("lyrics", 3500) if meta.get("lyrics") and not instrumental else ""
    if not prompt:
        raise ProviderError("Describe the song you want first." if not lyrics else
                            "Add a short style description (genre, mood, instruments) alongside your lyrics.", 400)
    body = {"model": meta["id"], "prompt": prompt}
    if meta.get("instrumental"):
        body["instrumental"] = instrumental
    if lyrics:
        body["lyrics"] = lyrics
    if meta.get("suno"):
        body.update({k: v for k, v in (("title", text("title", 80)), ("style", text("style", 1000)),
                                       ("negative_tags", text("negative_tags", 500))) if v})
        if raw.get("vocal_gender") in ("m", "f"):
            body["vocal_gender"] = raw["vocal_gender"]
    bounds = meta.get("duration")
    if bounds and raw.get("duration") not in (None, ""):
        try:
            duration = int(float(raw["duration"]))
        except (TypeError, ValueError):
            raise ProviderError("Length must be a number of seconds.", 400) from None
        if not bounds[0] <= duration <= bounds[1]:
            raise ProviderError(f"Length must be between {bounds[0]} and {bounds[1]} seconds for this model.", 400)
        body["duration"] = duration
    quote_token = text("quote_token", 4096)
    if quote_token:
        body["quote_token"] = quote_token
    return body


async def _make_song(job: dict, provider, key: str, body: dict, creation: str) -> None:
    try:
        output, cost = await provider.music(key, body)
        url = await keep(output, "mp3")
        library.finish_creation(creation, media=[url])
        library.set_params(creation, {"lyrics": body.get("lyrics"), "title": body.get("title"), "cost_usd": cost})
        job.update(status="done", result={"url": url, "model": body["model"], "prompt": body["prompt"],
                                          "lyrics": body.get("lyrics"), "title": body.get("title"), "cover_url": None,
                                          "cost_usd": cost, "trace_id": creation})
    except Exception as exc:  # noqa: BLE001 — the page is told whatever went wrong
        message = exc.message if isinstance(exc, ProviderError) else "Generation failed"
        log.warning("music generation failed: %s", exc)
        library.finish_creation(creation, error=message)
        job.update(status="failed", error=message)


@router.get("/studio/api/music/options")
async def music_options(request: Request):
    return current(request)[0].audio().get("music") or {"models": [], "default": None}


@router.post("/studio/api/music/generate")
async def music_generate(request: Request):
    provider, key = need_key(request)
    raw = await json_body(request)
    meta = _music_meta(provider, str(raw.get("model") or ""))
    if not meta:
        raise ProviderError("Pick a music model.", 400)
    body = _music_request(raw, meta)
    if sum(j["status"] == "running" for j in _jobs.values()) >= 3:
        raise ProviderError("You already have 3 songs generating — wait for one to finish.", 429)
    for old in [k for k, j in _jobs.items() if j["status"] != "running" and time.time() - j["created"] > 3600]:
        del _jobs[old]
    creation = library.add_creation(provider=provider.id, mode="audio_music", body=body, params=None, tool="music",
                                    running=True)
    job_id = uuid.uuid4().hex
    job = _jobs[job_id] = {"status": "running", "created": time.time(), "label": meta.get("label", meta["id"]),
                           "result": None, "error": None}
    job["task"] = asyncio.create_task(_make_song(job, provider, key, body, creation))
    return {"job_id": job_id}


@router.get("/studio/api/music/jobs/{job_id}")
async def music_job(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        return error(404, "unknown job")
    return {"status": job["status"], "result": job["result"], "error": job["error"]}


@router.get("/studio/api/music/history")
async def music_history(q: str = "", limit: int = 12, offset: int = 0):
    limit, offset = min(max(limit, 1), 50), max(offset, 0)
    query = q.strip()[:200]
    items = [{"trace_id": r["id"], "ts": r["ts"], "model": r["model"], "prompt": r["prompt"], "url": r["media"][0],
              "lyrics": (r["params"] or {}).get("lyrics"), "title": (r["params"] or {}).get("title"),
              "cover_url": None, "cost_usd": (r["params"] or {}).get("cost_usd")}
             for r in library.finished_creations(("audio_music",), limit=limit, offset=offset, query=query) if r["media"]]
    running = [{"job_id": job_id, "label": job["label"]} for job_id, job in reversed(_jobs.items())
               if job["status"] == "running"]
    return {"items": items, "total": library.count_creations(("audio_music",), query), "limit": limit,
            "offset": offset, "running": running}
