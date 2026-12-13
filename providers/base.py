"""What an API provider has to do. The app speaks one request format (the fields the page sends: `model`,
`prompt`, `aspect_ratio`, `duration_secs`, `resolution`, `start_image_url`, `input_references`, ...);
a provider turns it into its own API calls."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


class ProviderError(Exception):
    """Shown to the user as-is."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.message, self.status = message, status


@dataclass
class Output:
    """One generated file: a URL to download, or the bytes themselves."""
    url: Optional[str] = None
    content: Optional[bytes] = None
    content_type: str = ""


@dataclass
class VideoStatus:
    state: str                                   # "pending" | "done" | "failed"
    outputs: list[Output] = field(default_factory=list)
    error: Optional[str] = None
    extra: dict = field(default_factory=dict)    # passed through to the page (e.g. draft information)


class Provider:
    id: str
    name: str
    key_env: str                                 # environment variable that may hold the key
    key_url: str                                 # where a user creates a key
    key_placeholder: str = ""
    transcribe_models: list = []                 # speech-to-text models AI Clipping tries, cheapest first
    chat_models: list = []                       # chat models AI Clipping tries to pick the moments

    # ── models ───────────────────────────────────────────────────────────────────────────
    def catalog(self, kind: str) -> list[dict]:
        """Models for the picker, `kind` "video" or "image":
        [{key, label, creator, providers: [{slug, provider, modes, price, resolutions, durations, ...}]}]"""
        raise NotImplementedError

    def tool_models(self, tool: str) -> list[dict]:
        """Models for "edit", "extend" and "upscale" video. Empty when the provider has none."""
        return []

    def options(self) -> dict:
        """Which models support extra switches (sound, seed, 21:9, draft ...)."""
        return {}

    # ── calls ────────────────────────────────────────────────────────────────────────────
    async def check_key(self, key: str) -> None:
        """Raise `ProviderError` if the key does not work."""
        raise NotImplementedError

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        raise NotImplementedError

    async def start_video(self, key: str, body: dict) -> str:
        """Submit a video job and return its id."""
        raise NotImplementedError

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        raise NotImplementedError

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        """Upload a local reference file and return a URL the models can read."""
        raise NotImplementedError

    # ── audio ────────────────────────────────────────────────────────────────────────────
    def audio(self) -> dict:
        """{"speech_voices": [{id, label, model, voice}], "music": {"models": [...], "default": id},
        "voice_changer": {default_voice, default_model, models, voices}, "clone": {"price_usd": float}}.
        Leave a part out if the provider cannot do it."""
        return {}

    async def speech(self, key: str, model: str, voice: str, text: str) -> Output:
        raise ProviderError("This provider has no text to speech.", 400)

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str) -> dict:
        """Speech to text. Returns {"text", "duration", "segments": [{"start", "end", "text"}]}."""
        raise ProviderError("This provider has no speech to text.", 400)

    async def dub(self, key: str, body: dict) -> list[dict]:
        """Dub a video into another language: [{"type": "video" | "mixed" | "subtitle", "url", "name"}]."""
        raise ProviderError("This provider has no video dubbing.", 400)

    async def music(self, key: str, body: dict) -> tuple[Output, Optional[float]]:
        """The track and what it cost in USD, if known."""
        raise ProviderError("This provider has no music generation.", 400)

    async def clone_voice(self, key: str, sample: Path, content_type: str, name: str) -> tuple[str, str]:
        """(voice id, the speech model that can use it)."""
        raise ProviderError("This provider cannot clone voices.", 400)

    async def change_voice(self, key: str, content: bytes, filename: str, content_type: str, voice: str,
                           model: str) -> tuple[Output, Optional[float]]:
        raise ProviderError("This provider has no voice changer.", 400)

    def live_voice(self, key: str, query: str) -> tuple[str, dict]:
        """(WebSocket URL, headers) of the real-time voice changer."""
        raise ProviderError("This provider has no live voice changer.", 400)

    # ── AI Agent and studios ─────────────────────────────────────────────────────────────
    async def chat(self, key: str, body: dict) -> tuple[int, dict]:
        """An OpenAI-style chat completion (`messages`, `tools`): (HTTP status, reply)."""
        raise ProviderError("This provider has no chat models.", 400)

    async def lipsync(self, key: str, body: dict) -> str:
        raise ProviderError("This provider has no lip sync.", 400)

    async def lipsync_status(self, key: str, job_id: str) -> VideoStatus:
        raise ProviderError("This provider has no lip sync.", 400)

    async def face_swap(self, key: str, body: dict) -> str:
        raise ProviderError("This provider has no face swap.", 400)

    async def face_swap_status(self, key: str, job_id: str) -> VideoStatus:
        raise ProviderError("This provider has no face swap.", 400)

    def video_caps(self, slug: str) -> dict:
        """What a video model takes: {image, refs, durations, fixed_duration, ...}."""
        raise NotImplementedError

    def estimate_now(self, key: str, query: dict) -> dict:
        """`estimate` for callers that cannot wait asynchronously."""
        return {"available": False}

    async def estimate(self, key: str, query: dict) -> dict:
        """{"available": True, "total": usd, "max_total": usd} or {"available": False}."""
        return {"available": False}
