"""ImagineArt (https://imagine.art/api): pictures and video from its models, with your ImagineArt key.

The model list is read live from ImagineArt's public model endpoint (cached for six hours), so new models
show up without a release. Each model says what inputs it takes, and the picker is built from that: a model
that needs a first frame is offered as image to video, one that needs reference pictures as reference to
video, and so on. Prices come from the public cost endpoint (one credit is $0.003).

Generation is asynchronous for both pictures and video: submit, then poll. Local reference files are sent
through ImagineArt's asset upload, which returns a public URL the models can read.

Not offered here: the avatar model (it needs a voice clip, which the video page has no way to send), the
video upscaler and the image enhancer (single-purpose tools), and voices, music, lip sync and face swap
(ImagineArt has no such endpoints in this API)."""

from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import httpx

from .base import Output, Provider, ProviderError, VideoStatus

API = os.environ.get("IMAGINE_BASE_URL", "https://api.imagine.art/v1").rstrip("/")
TIMEOUT = httpx.Timeout(320.0, connect=15.0)
CATALOG_TTL = 6 * 3600
CREDIT_USD = 0.003
MAX_FILE_MB = 100
# Models the pages cannot drive: they need an input there is no field for, or they are tools, not generators.
SKIP = {"imagineart-frame-1.0", "imagineart-video-upscale", "imagineart-image-enhance"}


def _message(data: object, status: int) -> str:
    text = data.get("message") or data.get("error") if isinstance(data, dict) else ""
    if status == 401:
        return "ImagineArt did not accept this key."
    if status == 402:
        return "Your ImagineArt credits are too low for this. Add credits at platform.imagine.art."
    return str(text or f"ImagineArt returned an error ({status}).")[:400]


def _inputs(model: dict) -> dict:
    return {i["name"]: i for i in model.get("inputs") or []}


def _label(model_id: str) -> str:
    words = [w if any(c.isdigit() for c in w) else w.title() for w in model_id.split("-")]
    return " ".join(words).replace("Imagineart", "ImagineArt").replace("Gpt", "GPT")


def _creator(model_id: str) -> str:
    head = model_id.split("-")[0]
    return {"imagineart": "ImagineArt", "kling": "Kling", "seedance": "Seedance", "seedream": "Seedream",
            "minimax": "MiniMax", "nano": "Google", "gpt": "OpenAI", "grok": "xAI", "magi": "Magi",
            "happy": "HappyWan", "z": "Z-Image"}.get(head, head.title())


def _usd(x: float) -> str:
    return f"${x:.4f}".rstrip("0").rstrip(".") if x < 1 else f"${x:.2f}"


def _credits(cost: dict, factor_values: dict) -> Optional[float]:
    """Credits for one run at the given factor values, from a /cost entry; None if it cannot be worked out."""
    try:
        total = float(cost["base"])
    except (KeyError, TypeError, ValueError):
        return None
    for name, factor in (cost.get("factors") or {}).items():
        values = factor.get("values") or {}
        if not values:
            continue
        picked = factor_values.get(name, factor.get("default"))
        if picked is None or str(picked) not in values:
            return None
        total *= float(values[str(picked)])
    return total


def _image_row(model: dict, cost: dict) -> dict:
    inputs = _inputs(model)
    needs_refs = bool((inputs.get("image_urls") or {}).get("required"))
    credits = _credits(cost, {})
    price = credits * CREDIT_USD if credits else None
    ratios = [r for r in (inputs.get("aspect_ratio") or {}).get("values") or [] if r != "auto"]
    tiers = list((inputs.get("resolution") or {}).get("values") or [])
    return {"key": re.sub(r"[^a-z0-9]", "", model["id"].lower()), "label": _label(model["id"]),
            "creator": _creator(model["id"]), "providers": [{
                "slug": model["id"], "provider": "ImagineArt",
                "modes": ["reference_to_image"] if needs_refs else ["text_to_image"],
                "price": f"from {_usd(price)}/image" if price else None, "price_value": price, "end_image": False,
                "ratios": ratios or None, "img_tiers": tiers, "img_qualities": [], "custom_size": "",
                "durations": None, "ref_max_total_secs": None, "resolutions": [], "res_prices": None,
                "ref_video_billed": False, "default_resolution": None,
                "img_formats": [], "img_backgrounds": [], "img_format_text_only": False,
                "_inputs": inputs, "_cost": cost}]}


def _video_row(model: dict, cost: dict) -> dict:
    inputs = _inputs(model)
    modes = []
    if (inputs.get("image_url") or {}).get("required"):
        modes.append("image_to_video")
    elif (inputs.get("reference_image_urls") or {}).get("required"):
        modes.append("reference_to_video")
    else:
        modes.append("text_to_video")
    resolutions = list((inputs.get("resolution") or {}).get("values") or [])
    duration = inputs.get("duration") or {}
    if duration.get("values"):
        durations = [float(d) for d in duration["values"]]
    elif duration.get("min") is not None and duration.get("max") is not None:
        durations = [float(d) for d in range(int(duration["min"]), int(duration["max"]) + 1)]
    else:
        durations = []
    per_second = "duration" in str(cost.get("formula") or "")
    res_prices = {}
    if per_second:
        for res in resolutions or [""]:
            credits = _credits(cost, {"resolution": res} if res else {})
            if credits:
                res_prices[res] = round(credits * CREDIT_USD, 6)
    cheapest = min(res_prices.values()) if res_prices else None
    ratios = [r for r in (inputs.get("aspect_ratio") or {}).get("values") or [] if r not in ("auto", "adaptive")]
    return {"key": re.sub(r"[^a-z0-9]", "", model["id"].lower()), "label": _label(model["id"]),
            "creator": _creator(model["id"]), "providers": [{
                "slug": model["id"], "provider": "ImagineArt", "modes": modes,
                "price": f"from {_usd(cheapest)}/s" if cheapest else None, "price_value": cheapest,
                "end_image": "end_image_url" in inputs, "ratios": ratios or None, "img_tiers": [],
                "img_qualities": [], "custom_size": "", "durations": durations or None,
                "ref_max_total_secs": None, "resolutions": resolutions,
                "res_prices": {r: p for r, p in res_prices.items() if r} or None, "ref_video_billed": False,
                "default_resolution": min(res_prices, key=res_prices.get) if res_prices and "" not in res_prices
                else (resolutions[0] if resolutions else None),
                "img_formats": [], "img_backgrounds": [], "img_format_text_only": False,
                "_inputs": inputs, "_cost": cost, "_audio": "generate_audio" in inputs}]}


def _refs(body: dict, kind: str) -> list:
    out = []
    for ref in body.get("input_references") or []:
        if isinstance(ref, dict) and ref.get("type") == f"{kind}_url":
            url = (ref.get(f"{kind}_url") or {}).get("url")
            if url:
                out.append(url)
    return out


class ImagineArt(Provider):
    id = "imagineart"
    name = "ImagineArt"
    key_env = "IMAGINE_API_KEY"
    key_url = "https://platform.imagine.art"
    key_placeholder = "Your ImagineArt API key"

    def __init__(self) -> None:
        self._lists: dict[str, list] = {}
        self._at = 0.0
        self._lock = threading.Lock()

    # ── models ───────────────────────────────────────────────────────────────────────────
    def _load(self) -> None:
        with self._lock:
            if self._lists and time.time() - self._at < CATALOG_TTL:
                return
            try:
                models, cursor = [], None
                while True:
                    params = {"limit": 100}
                    if cursor:
                        params["cursor"] = cursor
                    response = httpx.get(API + "/models", params=params, timeout=30)
                    response.raise_for_status()
                    data = response.json()
                    models += data.get("data") or []
                    page = data.get("pagination") or {}
                    cursor = page.get("next_cursor")
                    if not page.get("has_more") or not cursor:
                        break
                try:
                    costs = httpx.get(API + "/cost", timeout=30).json().get("data") or {}
                except (httpx.HTTPError, ValueError):
                    costs = {}
            except (httpx.HTTPError, ValueError) as exc:
                if self._lists:
                    return           # keep the last good list
                raise ProviderError("Could not load the ImagineArt model list. Try again in a moment.") from exc
            usable = [m for m in models if m["id"] not in SKIP and not m.get("deprecated_at")]
            self._lists = {
                "image": [_image_row(m, (costs.get("image/generate") or {}).get(m["id"]) or {})
                          for m in usable if m.get("type") == "image"],
                "video": [_video_row(m, (costs.get("video/generate") or {}).get(m["id"]) or {})
                          for m in usable if m.get("type") == "video"]}
            self._at = time.time()

    def catalog(self, kind: str) -> list[dict]:
        self._load()
        rows = self._lists["image" if kind == "image" else "video"]
        return [{**r, "providers": [{k: v for k, v in p.items() if not k.startswith("_")} for p in r["providers"]]}
                for r in rows]

    def _host(self, kind: str, slug: str) -> dict:
        self._load()
        for row in self._lists[kind]:
            for p in row["providers"]:
                if p["slug"] == slug:
                    return p
        return {}

    def options(self) -> dict:
        self._load()
        hosts = [p for r in self._lists["video"] for p in r["providers"]]
        return {"caps": {}, "auto_locks_duration": [], "auto_upscale": [], "draft": [],
                "ultrawide": [p["slug"] for p in hosts if "21:9" in (p.get("ratios") or [])], "seed": [],
                "no_auto": [], "no_ref_video": [], "pinned": False, "prompt_extend": [],
                "audio": [p["slug"] for p in hosts if p.get("_audio")]}

    def video_caps(self, slug: str) -> dict:
        return {}

    # ── calls ────────────────────────────────────────────────────────────────────────────
    async def _call(self, key: str, method: str, path: str, **kwargs) -> tuple[int, dict]:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.request(method, API + path,
                                                headers={"Authorization": f"Bearer {key}"}, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach ImagineArt") from exc
        try:
            data = response.json()
        except ValueError:
            data = {}
        return response.status_code, data

    async def check_key(self, key: str) -> None:
        status, data = await self._call(key, "GET", "/usage/balance")
        if status >= 400:
            raise ProviderError(_message(data, status), status)

    async def publish_file(self, key: str, path: Path, content_type: str) -> str:
        """Upload a local reference file as an ImagineArt asset and return its public URL."""
        size = path.stat().st_size
        if size > MAX_FILE_MB * 2**20:
            raise ProviderError(f"A reference file can be at most {MAX_FILE_MB} MB with ImagineArt.", 400)
        status, data = await self._call(key, "POST", "/assets/files/uploads",
                                        json={"content_type": content_type, "content_length": size})
        upload = data.get("data") or {}
        if status >= 400 or not upload.get("upload_url") or not upload.get("id"):
            raise ProviderError(_message(data, status if status >= 400 else 502), status if status >= 400 else 502)
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                sent = await client.put(upload["upload_url"], content=path.read_bytes(),
                                        headers={"Content-Type": content_type})
        except httpx.HTTPError as exc:
            raise ProviderError("Could not upload the reference file to ImagineArt") from exc
        if sent.status_code >= 400:
            raise ProviderError("ImagineArt refused the reference file upload.", sent.status_code)
        for _ in range(30):                    # processing usually takes 10 to 30 seconds
            await asyncio.sleep(2)
            status, data = await self._call(key, "GET", f"/assets/files/{quote(str(upload['id']), safe='')}/status")
            state = (data.get("data") or {}).get("status")
            if state == "finished":
                return f"https://asset.imagine.art/processed/{upload['id']}"
            if state == "error":
                break
        raise ProviderError("ImagineArt could not process the reference file. Try another file.")

    def _input(self, host: dict, body: dict, kind: str) -> dict:
        """The app's request fields, cut down to the inputs this model actually takes.

        ImagineArt rejects any field the model does not list, so nothing extra is sent."""
        inputs = host.get("_inputs") or {}
        values: dict = {}
        prompt = (body.get("prompt") or "").strip()
        if "prompt" in inputs and prompt:
            values["prompt"] = prompt[:inputs["prompt"].get("max_length") or len(prompt)]
        ratio = body.get("aspect_ratio")
        if "aspect_ratio" in inputs and ratio not in (None, "", "auto"):
            allowed = inputs["aspect_ratio"].get("values") or []
            if ratio in allowed:
                values["aspect_ratio"] = ratio
            elif "adaptive" in allowed:
                values["aspect_ratio"] = "adaptive"
        if "resolution" in inputs:
            allowed = inputs["resolution"].get("values") or []
            wanted = body.get("resolution") if kind == "video" else (body.get("resolution") or body.get("quality"))
            match = next((a for a in allowed if str(a).lower() == str(wanted or "").lower()), None)
            if match:
                values["resolution"] = match
            elif inputs["resolution"].get("required") and allowed:
                values["resolution"] = allowed[-1]
        if kind == "video":
            if "duration" in inputs and body.get("duration_secs"):
                seconds = int(round(float(body["duration_secs"])))
                spec = inputs["duration"]
                if spec.get("values"):
                    choices = [int(d) for d in spec["values"]]
                    seconds = min(choices, key=lambda d: abs(d - seconds))
                    values["duration"] = str(seconds) if str(seconds) in spec["values"] else seconds
                else:
                    low, high = spec.get("min"), spec.get("max")
                    if low is not None:
                        seconds = max(int(low), seconds)
                    if high is not None:
                        seconds = min(int(high), seconds)
                    values["duration"] = seconds
            if "generate_audio" in inputs and "generate_audio" in body:
                values["generate_audio"] = bool(body["generate_audio"])
            if "image_url" in inputs and body.get("start_image_url"):
                values["image_url"] = body["start_image_url"]
            if "end_image_url" in inputs and body.get("end_image_url"):
                values["end_image_url"] = body["end_image_url"]
            for name, ref_kind in (("reference_image_urls", "image"), ("reference_video_urls", "video"),
                                   ("reference_audio_urls", "audio")):
                if name in inputs:
                    urls = _refs(body, ref_kind)
                    if urls:
                        values[name] = urls[:inputs[name].get("max_items") or len(urls)]
        else:
            if "image_urls" in inputs:
                urls = _refs(body, "image")
                if urls:
                    values["image_urls"] = urls[:inputs["image_urls"].get("max_items") or len(urls)]
        return values

    async def _submit(self, key: str, kind: str, body: dict) -> str:
        host = self._host(kind, body["model"])
        if not host:
            raise ProviderError(f"ImagineArt has no {kind} model called {body['model']}.", 400)
        values = self._input(host, body, kind)
        missing = [name for name, spec in (host.get("_inputs") or {}).items()
                   if spec.get("required") and values.get(name) in (None, "", [])]
        if missing:
            raise ProviderError(f"This model needs {', '.join(missing)} before it can run.", 400)
        status, data = await self._call(key, "POST", f"/{kind}/generate",
                                        json={"model": body["model"], "input": values})
        generation = data.get("data") or {}
        if status >= 400 or not generation.get("id"):
            raise ProviderError(_message(data, status if status >= 400 else 502), status if status >= 400 else 502)
        return str(generation["id"])

    async def _status(self, key: str, job_id: str) -> dict:
        status, data = await self._call(key, "GET", f"/generations/{quote(job_id, safe='')}/status")
        if status >= 400:
            raise ProviderError(_message(data, status), status)
        return data.get("data") or {}

    @staticmethod
    def _outputs(generation: dict, field: str) -> list[Output]:
        return [Output(url=item["url"]) for item in generation.get(field) or []
                if isinstance(item, dict) and item.get("url")]

    async def generate_image(self, key: str, body: dict) -> list[Output]:
        outputs: list[Output] = []
        for _ in range(max(1, int(body.get("n") or 1))):
            job_id = await self._submit(key, "image", body)
            for _ in range(200):               # poll every 3 seconds, stop after about 10 minutes
                await asyncio.sleep(3)
                try:
                    generation = await self._status(key, job_id)
                except ProviderError as exc:
                    if exc.status == 429 or exc.status >= 500:
                        continue          # transient; the job is still running upstream
                    raise
                if generation.get("status") == "completed":
                    outputs += self._outputs(generation, "images")
                    break
                if generation.get("status") == "failed":
                    raise ProviderError("ImagineArt could not make this picture. The credits are refunded; "
                                        "try again or change the prompt.")
            else:
                raise ProviderError("ImagineArt is taking too long with this picture. Try again in a moment.")
        if not outputs:
            raise ProviderError("No image was returned")
        return outputs

    async def start_video(self, key: str, body: dict) -> str:
        return await self._submit(key, "video", body)

    async def video_status(self, key: str, job_id: str) -> VideoStatus:
        try:
            generation = await self._status(key, job_id)
        except ProviderError as exc:
            if exc.status == 429 or exc.status >= 500:
                return VideoStatus("pending")   # transient; ask again on the next poll
            return VideoStatus("failed", error=exc.message)
        state = generation.get("status")
        if state == "failed":
            return VideoStatus("failed", error="ImagineArt could not make this video. The credits are refunded; "
                                                "try again or change the prompt.")
        if state != "completed":
            return VideoStatus("pending")
        outputs = self._outputs(generation, "videos")
        if not outputs:
            return VideoStatus("failed", error="The video finished but no file came back. Try again.")
        return VideoStatus("done", outputs=outputs)

    # ── what the pages ask before a run ──────────────────────────────────────────────────
    def _quote(self, query: dict) -> dict:
        try:
            if query.get("kind") == "image":
                host = self._host("image", query.get("model", ""))
                credits = _credits(host.get("_cost") or {}, {"resolution": query.get("resolution")})
                total = credits * CREDIT_USD * max(1, int(float(query.get("n") or 1))) if credits else None
            else:
                host = self._host("video", query.get("model", ""))
                seconds = float(query.get("duration_secs") or 0)
                credits = _credits(host.get("_cost") or {}, {"resolution": query.get("resolution")})
                if credits and "duration" in str((host.get("_cost") or {}).get("formula") or ""):
                    total = credits * CREDIT_USD * seconds if seconds else None
                else:
                    total = credits * CREDIT_USD if credits else None
        except (ValueError, ProviderError):
            total = None
        return {"available": True, "total": round(total, 6), "max_total": round(total, 6)} if total \
            else {"available": False}

    def estimate_now(self, key: str, query: dict) -> dict:
        return self._quote(query)

    async def estimate(self, key: str, query: dict) -> dict:
        return await asyncio.to_thread(self._quote, query)


provider = ImagineArt()
