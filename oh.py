#!/usr/bin/env python3
"""Open Higgsfield from the terminal and from AI assistants.

    python oh.py image "a red panda in a teacup"            make a picture (add --ref photo.png to edit one)
    python oh.py upscale-image photo.png                    make a picture sharper and bigger
    python oh.py video "a red panda surfing"                make a video (add --image start.png to animate a picture)
    python oh.py edit-video clip.mp4 "make it rain"         change a video you have
    python oh.py extend-video clip.mp4 "the panda waves"    continue a video
    python oh.py upscale-video clip.mp4 --resolution 4k     sharper, bigger video
    python oh.py motion-control dance.mp4 person.png        a person's photo performs the moves of a video
    python oh.py remix clip.mp4 new-person.png              put another person or object into a video
    python oh.py lip-sync --image face.png --text "Hello"   a photo talks (or --video clip.mp4 to dub a video)
    python oh.py face-swap clip.mp4 face.png --i-have-the-rights
    python oh.py speech "Hello there" --voice nova          text to speech (`oh voices` lists the voices)
    python oh.py music "calm piano, rain" --instrumental     a song (add --lyrics for vocals)
    python oh.py change-voice me.m4a --voice jessica         say a recording in another voice
    python oh.py clone-voice sample.wav --name "My voice" --i-have-the-rights
    python oh.py voices                                      the voices you can use, yours included
    python oh.py models --kind edit-video                   what you can pick, with prices
    python oh.py status <id>                                check a video that was still running
    python oh.py history                                    your latest creations
    python oh.py mcp                                        an MCP server for Claude Code, Cursor, Codex and others

Files can be paths on this computer (they are uploaded to your library) or links. It talks to the Open Higgsfield app
that is running (`python app.py`, the desktop app, or the hosted site), so everything lands in the same library, with
the same API key and provider. Nothing to install: Python 3.9+ and the standard library only (ffprobe, if you have
it, makes price quotes for videos and audio exact).

Settings (all optional):
    OH_URL            where the app runs (default http://127.0.0.1:8787; the hosted one is
                      https://videorouter.sh/open-higgsfield)
    OH_API_KEY        a key to send with each request (the app on your computer uses its own key when this is empty;
                      the hosted app always needs it, and it names your library there)
    OH_PROVIDER       videorouter, openrouter, vercel or imagineart (default: the app's)
    OH_MAX_COST_USD   refuse a job that is quoted above this price (default 5; the MCP server always applies it)
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

URL = os.environ.get("OH_URL", "http://127.0.0.1:8787").rstrip("/")
_parts = urllib.parse.urlparse(URL)
ORIGIN = f"{_parts.scheme}://{_parts.netloc}"      # links the app hands back start at "/", already with its prefix when hosted
MAX_COST = float(os.environ.get("OH_MAX_COST_USD") or 5)
WAIT_SECS = 900
POLL_SECS = 5


class OhError(Exception):
    """Printed as-is."""


# ── talking to the app ───────────────────────────────────────────────────────────────────
def _cookies() -> str:
    key, provider = os.environ.get("OH_API_KEY", "").strip(), os.environ.get("OH_PROVIDER", "").strip()
    if provider and not key:
        return f"oh_provider={provider}"
    if key:
        return f"oh_provider={provider or 'videorouter'}; oh_key_{provider or 'videorouter'}={key}"
    return ""


def call(method: str, path: str, body=None, form: tuple = None, timeout: float = 900, fields: dict = None, raw: bool = False):
    """JSON in, JSON out. `form` is a file to upload (with text `fields`); `raw` answers (bytes, headers) instead."""
    headers, data = {"Cookie": _cookies()} if _cookies() else {}, None
    if form:
        boundary = uuid.uuid4().hex
        name, content, content_type = form
        text = "".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in (fields or {}).items())
        data = (text + f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                f"Content-Type: {content_type}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    request = urllib.request.Request(URL + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload, reply_headers = response.read(), response.headers
    except urllib.error.HTTPError as exc:
        try:
            message = json.loads(exc.read()).get("error", {}).get("message")
        except (ValueError, AttributeError):
            message = None
        raise OhError(message or f"The app answered HTTP {exc.code}.") from None
    except (urllib.error.URLError, OSError):
        raise OhError(f"Open Higgsfield is not running at {URL}. Start it with `python app.py` (or open the desktop app), "
                      "or set OH_URL.") from None
    if raw:
        return payload, reply_headers
    try:
        return json.loads(payload)
    except ValueError:
        raise OhError("The app sent an answer that is not JSON. Is OH_URL the Open Higgsfield app?") from None


def source(value: str) -> str:
    """A link stays a link; a file on this computer goes into the library first."""
    if re.match(r"^(https?://|/files/)", value):
        return value
    file = Path(value).expanduser()
    if not file.is_file():
        raise OhError(f"File not found: {value}")
    return call("POST", "/studio/api/uploads", form=(file.name, file.read_bytes(),
                                                      mimetypes.guess_type(file.name)[0] or "application/octet-stream"))["url"]


def probe(value: str) -> dict:
    """Length and size of a local video or audio file, when ffprobe is there. {} otherwise."""
    file = Path(value).expanduser()
    if not shutil.which("ffprobe") or not file.is_file():
        return {}
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height:format=duration", "-of", "json", str(file)],
                             capture_output=True, text=True, timeout=30).stdout
        info = json.loads(out)
        stream = (info.get("streams") or [{}])[0]
        return {"secs": float(info["format"]["duration"]), "w": stream.get("width"), "h": stream.get("height")}
    except (ValueError, KeyError, OSError, subprocess.SubprocessError):
        return {}


def download(url: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / Path(urllib.parse.urlparse(url).path).name
    try:
        with urllib.request.urlopen(ORIGIN + url if url.startswith("/") else url, timeout=300) as response:
            target.write_bytes(response.read())
    except (urllib.error.URLError, OSError):
        raise OhError("Could not download the result. It is saved in your library.") from None
    return target


# ── models ───────────────────────────────────────────────────────────────────────────────
# Models of the tools whose lists the app does not serve: Motion Control, Remix and Lip Sync. The resolution is what the
# app sends with that model.
MOTION = ["atlascloud/kling-v3.0-motion-control-std", "atlascloud/kling-v3.0-motion-control-pro",
          "atlascloud/kling-v2.6-motion-control-std", "atlascloud/kling-v2.6-motion-control-pro",
          "atlascloud/wan-2.2-animate-move-std", "atlascloud/wan-2.2-animate-move-pro",
          "atlascloud/wan-2.2-animate-mix-std", "atlascloud/wan-2.2-animate-mix-pro"]
SWAP_MOTION = ["atlascloud/kling-v2.6-motion-control-pro", "atlascloud/kling-v2.6-motion-control-std",
               "atlascloud/kling-v3.0-motion-control-pro", "atlascloud/kling-v3.0-motion-control-std",
               "novita/kling-motion-control-pro", "novita/kling-motion-control-std"]
SWAP_PROMPT = ("Replace the person or object in the video with the one in the reference image. Keep the scene, camera, "
               "lighting and motion unchanged.")
REMIX = {   # model: (mode, most photos, takes resolution, takes a prompt, always-sent prompt)
    "higgsfield/genjutsu-motion-transfer": ("transfer", 8, True, True, ""),
    "higgsfield/genjutsu-light-motion-transfer": ("transfer", 8, True, True, ""),
    "atlascloud/wan-2.2-animate-mix-std": ("transfer", 1, False, False, ""),
    "atlascloud/wan-2.2-animate-mix-pro": ("transfer", 1, False, False, ""),
    "higgsfield/genjutsu-object-swap": ("swap", 8, True, True, ""),
    "wavespeed/seedance-2.0-edit": ("swap", 1, True, True, SWAP_PROMPT)}
LIPSYNC_IMAGE = {"fal/h3-max-lipsync": "480P", "atlascloud/infinitetalk": "480p", "fal/heygen-avatar4-image-to-video": None,
                 "fal/sync-lipsync-v3-image": None, "atlascloud/omnihuman-v2": None, "fal/omnihuman-v2": "480p",
                 "wavespeed/pruna-p-video-2-pro-avatar": "768p", "wavespeed/infinitetalk-fast": None}
LIPSYNC_VIDEO = ["fal/sync-lipsync-v3", "fal/sync-lipsync-react-1", "fal/sync-lipsync-v2-pro", "fal/sync-lipsync-v2",
                 "fal/sync-lipsync", "fal/veed-lipsync-v2", "fal/heygen-v3-lipsync-precision", "fal/heygen-v3-lipsync-speed"]
KINDS = ("image", "video", "edit-video", "extend-video", "upscale-video", "motion-control", "remix", "lip-sync",
         "speech", "music", "voice-changer")


def money(text) -> float | None:
    found = re.search(r"\$([\d.]+)", str(text or ""))
    return float(found.group(1)) if found else None


def list_models(kind: str = "video", search: str = "", limit: int = 40) -> list[dict]:
    """Models you can pick, cheapest first. `model` is the name to pass back."""
    rows: list[dict] = []
    if kind in ("image", "video"):
        for model in call("GET", "/studio/api/catalog?kind=" + kind)["models"]:
            for host in model.get("providers") or []:
                rows.append({"model": host["slug"], "name": model.get("label"), "by": model.get("creator"),
                             "modes": host.get("modes"), "price": host.get("price"), "_cost": host.get("price_value"),
                             "durations": host.get("durations"), "resolutions": host.get("resolutions") or None,
                             "aspect_ratios": host.get("ratios")})
    elif kind in ("edit-video", "extend-video", "upscale-video"):
        for m in call("GET", f"/studio/api/{kind}/models")["models"]:
            rows.append({"model": m["slug"], "name": m.get("family"), "by": m.get("provider"), "price": m.get("price"),
                         "_cost": money(m.get("price")), "resolutions": m.get("res") or m.get("options"),
                         "photos": m.get("photos"), "needs_photo": m.get("needs_photo"),
                         "durations": [m["min"], m["max"]] if m.get("min") else None,
                         "presets": [p["id"] for p in m.get("presets") or []] or None})
    elif kind == "motion-control":
        rows = [{"model": m, "name": "Motion Control" if "motion" in m else "Wan Animate"} for m in MOTION]
    elif kind == "remix":
        rows = [{"model": m, "name": "Remix " + v[0], "photos": v[1], "takes_prompt": v[3]} for m, v in REMIX.items()]
    elif kind == "lip-sync":
        rows = ([{"model": m, "name": "photo + audio", "resolution": r} for m, r in LIPSYNC_IMAGE.items()] +
                [{"model": m, "name": "video + audio"} for m in LIPSYNC_VIDEO])
    elif kind == "speech":
        rows = [{"model": v["id"], "name": v["label"], "by": v["source"], "engine": v.get("model")}
                for v in call("GET", "/studio/api/pet-lipsync/options")["voices"]]
    elif kind == "music":
        for m in call("GET", "/studio/api/music/options")["models"]:
            rows.append({"model": m["id"], "name": m.get("label"), "by": m.get("creator"), "price": m.get("price"),
                         "_cost": m.get("usd_per_song"), "lyrics": m.get("lyrics"), "instrumental": m.get("instrumental"),
                         "durations": m.get("duration")})
    elif kind == "voice-changer":
        options = call("GET", "/studio/api/voice-changer/options")
        rows = [{"model": v["id"], "name": v["name"], "by": v.get("source"), "style": ", ".join(
            x for x in (v.get("gender"), v.get("accent"), v.get("style")) if x)} for v in options["voices"]]
    else:
        raise OhError("kind must be one of: " + ", ".join(KINDS))
    words = search.lower().split()
    rows = [r for r in rows if all(w in f"{r['model']} {r.get('name') or ''} {r.get('by') or ''}".lower() for w in words)]
    rows.sort(key=lambda r: (r.get("_cost") is None, r.get("_cost") or 0, r["model"]))      # cheapest first
    return [{k: v for k, v in r.items() if k != "_cost" and v is not None} for r in rows[:max(1, limit)]]


def pick(kind: str, need=None) -> str:
    """The cheapest model of a kind; `need(row)` keeps only the rows that qualify."""
    rows = [r for r in list_models(kind, limit=1000) if not need or need(r)]
    if not rows:
        raise OhError("No model fits. Check your API key in Settings, or pick one with `oh models`.")
    return rows[0]["model"]


# ── things that cost money ───────────────────────────────────────────────────────────────
def quote(query: dict | None) -> float | None:
    if not query:
        return None
    flat = {k: v for k, v in query.items() if v not in (None, "")}
    try:
        answer = call("GET", "/studio/api/estimate?" + urllib.parse.urlencode(flat), timeout=30)
    except OhError:
        return None
    return answer.get("max_total") or answer.get("total") if answer.get("available") else None


def start_job(path: str, body: dict, query: dict | None = None, confirm=None, price: float | None = None,
              prefix: str = "") -> dict:
    """Quote it, refuse it above OH_MAX_COST_USD, let `confirm(model, price)` say no, then start it."""
    price = price if price is not None else quote(query)
    if price is not None and price > MAX_COST:
        raise OhError(f"This is quoted at up to ${price:.2f}, above your limit of ${MAX_COST:.2f}. "
                      "Raise OH_MAX_COST_USD to allow it, or pick a cheaper model.")
    if confirm and not confirm(body["model"], price):
        raise OhError("Cancelled. Nothing was charged.")
    answer = call("POST", path, body)
    return {"id": prefix + (answer.get("id") or answer["job_id"]), "model": body["model"], "price": price}


def video_status(job_id: str, out: str = ".") -> dict:
    if job_id.startswith("music:"):
        return music_status(job_id, out)
    status = call("GET", "/studio/api/generate/video/" + urllib.parse.quote(job_id, safe=""))
    if status.get("status") == "completed":
        files = [str(download(item["url"], Path(out).expanduser())) for item in status.get("data") or []]
        return {"id": job_id, "status": "completed", "files": files,
                "urls": [ORIGIN + item["url"] for item in status.get("data") or []]}
    if status.get("status") == "failed":
        return {"id": job_id, "status": "failed", "error": status.get("error") or "Generation failed."}
    return {"id": job_id, "status": "running"}


def music_status(job_id: str, out: str = ".") -> dict:
    status = call("GET", "/studio/api/music/jobs/" + urllib.parse.quote(job_id.split(":", 1)[1], safe=""))
    if status["status"] == "done":
        url = status["result"]["url"]
        return {"id": job_id, "status": "completed", "files": [str(download(url, Path(out).expanduser()))], "urls": [ORIGIN + url]}
    if status["status"] == "failed":
        return {"id": job_id, "status": "failed", "error": status.get("error") or "Generation failed."}
    return {"id": job_id, "status": "running"}


def wait_video(job_id: str, out: str = ".", timeout: float = WAIT_SECS) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        status = video_status(job_id, out)
        if status["status"] != "running" or time.monotonic() >= deadline:
            return status
        time.sleep(POLL_SECS)


def history(limit: int = 10, tool: str = "") -> list[dict]:
    items = call("GET", "/studio/api/history?" + urllib.parse.urlencode({"limit": max(1, min(limit, 50)), "tool": tool}))["items"]
    return [{"model": i["model"], "prompt": i["prompt"], "kind": i["mode"], "running": i["running"], "error": i["error"],
             "files": [ORIGIN + u for u in i["media_urls"]], "id": i["video_id"], "when": i["ts"]} for i in items]


def refs(urls: list[str], kind: str = "image") -> list[dict]:
    return [{"type": f"{kind}_url", f"{kind}_url": {"url": u}} for u in urls]


def cheapest(models, fits) -> str | None:
    rows = [m for m in models if fits(m)]
    return min(rows, key=lambda m: money(m.get("price")) or 1e9)["slug"] if rows else None


# ── the tools ────────────────────────────────────────────────────────────────────────────
# One table drives both the command line and the MCP server. Each tool's build(a) returns what to send:
#   {"path", "body", "query"} for a job (a video, lip sync or face swap), {"body"} for a picture (answered at once).
def build_image(a: dict) -> dict:
    files = [source(r) for r in a.get("reference_images") or []]
    body = {"model": a.get("model") or pick("image", (lambda r: "reference_to_image" in (r.get("modes") or [])) if files else None),
            "prompt": a["prompt"], "n": max(1, min(int(a.get("n") or 1), 10))}
    for field in ("aspect_ratio", "resolution"):
        if a.get(field):
            body[field] = a[field]
    if files:
        body["input_references"] = refs(files)
    return {"body": body}


def build_upscale_image(a: dict) -> dict:
    return {"body": {"model": a.get("model") or "fal/clarity-upscaler",
                     "input_references": [{"image_url": {"url": source(a["image"])}}]}}


def build_video(a: dict) -> dict:
    start = source(a["start_image"]) if a.get("start_image") else ""
    model = a.get("model") or pick("video", (lambda r: "image_to_video" in (r.get("modes") or [])) if start else None)
    body = {"model": model, "prompt": a["prompt"]}
    for field, value in (("duration_secs", a.get("duration")), ("aspect_ratio", a.get("aspect_ratio")),
                         ("resolution", a.get("resolution"))):
        if value:
            body[field] = value
    if start:
        body["start_image_url"] = start
    query = {"kind": "video", "model": model, "aspect_ratio": body.get("aspect_ratio"),
             "duration_secs": body.get("duration_secs"), "resolution": body.get("resolution")}
    return {"path": "/studio/api/generate/video", "body": body, "query": query}


# Edit defaults go by what does the edit, not by price: the cheapest row (Pika Additions) ignored "make it rain".
EDIT_DEFAULT = "fal/flux-3-edit-video"                  # words only; takes no photos
EDIT_PHOTO_DEFAULT = "botsmart/seedance-2.5-flash"      # takes reference photos


def pick_edit_model(models: dict, photos: int, secs: float | None) -> str | None:
    """The default for this edit if it fits, else the first row that does, in the studio's own order."""
    def fits(m):
        if secs and m.get("max_clip_secs") and secs > m["max_clip_secs"]:
            return False
        return (m.get("photos") or 0) >= photos if photos else bool(m.get("uses_prompt") and not m.get("needs_photo"))
    first = EDIT_PHOTO_DEFAULT if photos else EDIT_DEFAULT
    return next((slug for slug in (first, *models) if slug in models and fits(models[slug])), None)


def build_edit_video(a: dict) -> dict:
    photos = [source(p) for p in a.get("photos") or []]
    models = {m["slug"]: m for m in call("GET", "/studio/api/edit-video/models?photos=1")["models"]}
    secs = probe(a["video"]).get("secs")
    model = a.get("model") or pick_edit_model(models, len(photos), secs)
    if model not in models:
        raise OhError("Pick an edit model with `oh models --kind edit-video`.")
    m, video = models[model], source(a["video"])
    if m.get("needs_photo") and not photos:
        raise OhError("This model needs a reference photo (--photo).")
    if not a.get("prompt") and m.get("uses_prompt") and not m.get("needs_photo"):
        raise OhError("Describe the change you want.")
    body = {"model": model, "studio_tool": "edit_video", "input_video_url": video}
    if a.get("prompt") and m.get("uses_prompt"):
        body["prompt"] = a["prompt"]
    if a.get("resolution"):
        body["resolution"] = a["resolution"]
    inputs = refs(photos)
    if m.get("via_refs"):
        del body["input_video_url"]
        inputs.insert(0, refs([video], "video")[0])
        body["task_type"] = "edit"
    if inputs:
        body["input_references"] = inputs
    return {"path": "/studio/api/generate/video", "body": body,
            "query": {"kind": "video", "model": model, "resolution": body.get("resolution"), "duration_secs": secs,
                      "ref_video_secs": secs}}


def build_extend_video(a: dict) -> dict:
    models = {m["slug"]: m for m in call("GET", "/studio/api/extend-video/models")["models"]}
    model = a.get("model") or cheapest(models.values(), lambda m: True)
    if model not in models:
        raise OhError("Pick an extend model with `oh models --kind extend-video`.")
    m = models[model]
    duration = int(min(max(float(a.get("duration") or m["min"]), m["min"]), m["max"]))
    res = a.get("resolution") or ("720p" if "720p" in m["res"] else m["res"][0])
    body = {"model": model, "prompt": a["prompt"], "input_references": refs([source(a["video"])], "video"),
            "duration_secs": duration, "resolution": res}
    seedance = bool(re.search(r"seedance-2[.-]5", model, re.I))
    if seedance:
        body["task_type"] = "extend"
    secs = probe(a["video"]).get("secs")
    return {"path": "/studio/api/generate/video", "body": body,
            "query": {"kind": "video", "model": model, "duration_secs": duration, "resolution": res,
                      "task_type": "extend" if seedance else None, "ref_video_secs": secs if seedance else None}}


def build_upscale_video(a: dict) -> dict:
    models = {m["slug"]: m for m in call("GET", "/studio/api/upscale-video/models")["models"]}
    model = a.get("model") or next(iter(models), None)
    if model not in models:
        raise OhError("Pick an upscale model with `oh models --kind upscale-video`.")
    m = models[model]
    body = {"model": model, "input_video_url": source(a["video"])}
    res = a.get("resolution") or (m.get("default") if m.get("control") not in (None, "none") else None)
    if res:
        body["resolution"] = res
    if a.get("preset") or m.get("presets"):
        body["upscale_preset"] = a.get("preset") or "proteus"
    info = probe(a["video"])
    query = {"upscale": 1, "model": model, "in_w": info.get("w"), "in_h": info.get("h"), "in_secs": info.get("secs"),
             "out_res": res} if info else None
    return {"path": "/studio/api/generate/video", "body": body, "query": query}


def build_motion(a: dict) -> dict:
    model, orientation = a.get("model") or MOTION[0], a.get("orientation") or "video"
    if orientation == "image" and model not in SWAP_MOTION:
        raise OhError("Pick one of the Kling motion control models for --orientation image.")
    video = source(a["video"])
    body = {"model": model, "start_image_url": source(a["image"])}
    if orientation == "image":
        body["input_references"] = refs([video], "video")
    else:
        body["input_video_url"] = video
    return {"path": "/studio/api/generate/video", "body": body,
            "query": {"motion": 1, "model": model, "orientation": orientation, "in_secs": probe(a["video"]).get("secs")}}


def build_remix(a: dict) -> dict:
    mode = a.get("mode") or "transfer"
    model = a.get("model") or next(m for m, v in REMIX.items() if v[0] == mode)
    if model not in REMIX:
        raise OhError("Pick a remix model with `oh models --kind remix`.")
    _, most, takes_res, takes_prompt, fixed = REMIX[model]
    photos = [source(p) for p in a["images"]]
    if len(photos) > most:
        raise OhError(f"This model takes at most {most} photo(s).")
    body = {"model": model, "input_video_url": source(a["video"]), "input_references": refs(photos)}
    resolution = a.get("resolution") or "720p"
    if takes_res:
        body["resolution"] = resolution
    prompt = (fixed + (" " + a["prompt"] if a.get("prompt") else "")).strip() if takes_prompt else ""
    if prompt:
        body["prompt"] = prompt
    return {"path": "/studio/api/generate/video", "body": body,
            "query": {"motion": 1, "orientation": "video", "model": model, "resolution": resolution if takes_res else None,
                      "in_secs": probe(a["video"]).get("secs")}}


def build_lip_sync(a: dict) -> dict:
    face, clip = a.get("image"), a.get("video")
    if bool(face) == bool(clip):
        raise OhError("Give a photo (--image) or a video (--video), not both.")
    if bool(a.get("audio")) == bool(a.get("text")):
        raise OhError("Give the speech as a file (--audio) or as text (--text).")
    model = a.get("model") or ("fal/h3-max-lipsync" if face else LIPSYNC_VIDEO[0])
    secs = probe(a["audio"]).get("secs") if a.get("audio") else None
    if a.get("text"):
        spoken = call("POST", "/studio/api/pet-lipsync/tts",
                      {"text": a["text"], "model": "tts-1", "voice": a.get("voice") or "alloy"})["url"]
        secs = max(2.0, len(a["text"].split()) / 2.5)
    else:
        spoken = source(a["audio"])
    body = {"audio_url": spoken, "model": model, ("image_url" if face else "video_url"): source(face or clip)}
    resolution = LIPSYNC_IMAGE.get(model)
    if resolution:
        body["resolution"] = resolution
    if a.get("prompt"):
        body["prompt"] = a["prompt"]
    return {"path": "/studio/api/generate/lipsync", "body": body,
            "query": {"lipsync": 1, "model": model, "audio_secs": secs or 10, "resolution": resolution}}


def build_face_swap(a: dict) -> dict:
    if a.get("i_have_the_rights") is not True:
        raise OhError("Only swap in a face you have the right to use. Confirm with --i-have-the-rights (i_have_the_rights).")
    return {"path": "/studio/api/generate/face-swap", "body": {
        "model": a.get("model") or "segmind/hyperswap-video-faceswap", "video_url": source(a["video"]),
        "face_image_url": source(a["face"]), "source_face_consent": True}}


def find_voice(wanted: str) -> dict:
    """A voice by id or by name (case does not matter); `oh voices` lists them."""
    voices = call("GET", "/studio/api/pet-lipsync/options")["voices"]
    for v in voices:
        if wanted.lower() in (str(v["id"]).lower(), str(v["label"]).lower(), str(v.get("voice") or "").lower()):
            return v
    raise OhError(f"No voice called {wanted!r}. See `oh voices`.")


def run_speech(a: dict, out: str, confirm=None) -> dict:
    voice = find_voice(a.get("voice") or "alloy")
    answer = call("POST", "/studio/api/pet-lipsync/tts", {"text": a["text"], "model": voice["model"], "voice": voice["voice"]})
    return {"files": [str(download(answer["url"], Path(out).expanduser()))], "urls": [ORIGIN + answer["url"]],
            "voice": voice["id"], "model": voice["model"]}


def run_change_voice(a: dict, out: str, confirm=None) -> dict:
    options = call("GET", "/studio/api/voice-changer/options")
    voice, model = a.get("voice") or options["default_voice"], a.get("model") or options["default_model"]
    if voice not in {v["id"] for v in options["voices"]}:
        raise OhError(f"No voice called {voice!r}. See `oh models --kind voice-changer`.")
    rate = next((m["usd_per_minute"] for m in options["models"] if m["id"] == model), None)
    if rate is None:
        raise OhError("That model is not in `oh models --kind voice-changer`. Leave --model out for the default.")
    file = Path(a["audio"]).expanduser()
    if not file.is_file():
        raise OhError(f"File not found: {a['audio']}")
    secs = probe(a["audio"]).get("secs")
    price = round(rate * secs / 60, 4) if secs else None
    if price is not None and price > MAX_COST:
        raise OhError(f"This is quoted at up to ${price:.2f}, above your limit of ${MAX_COST:.2f}. Raise OH_MAX_COST_USD to allow it.")
    if confirm and not confirm(model, price):
        raise OhError("Cancelled. Nothing was charged.")
    content, headers = call("POST", "/studio/api/voice-changer/convert", form=(
        file.name, file.read_bytes(), mimetypes.guess_type(file.name)[0] or "audio/mpeg"),
        fields={"voice": voice, "model": model}, raw=True)
    kind = (headers.get("content-type") or "audio/mpeg").split(";")[0]
    target = Path(out).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    saved = target / f"{file.stem}-{voice}{mimetypes.guess_extension(kind) or '.mp3'}"
    saved.write_bytes(content)
    return {"files": [str(saved)], "voice": voice, "model": model, "price_usd": price,
            "cost_usd": float(headers["x-llmrouter-cost-usd"]) if headers.get("x-llmrouter-cost-usd") else None}


def build_music(a: dict) -> dict:
    options = call("GET", "/studio/api/music/options")
    models = {m["id"]: m for m in options["models"]}
    model = a.get("model") or options.get("default")
    if model not in models:
        raise OhError("Pick a model from `oh models --kind music`.")
    m = models[model]
    if a.get("lyrics") and not m.get("lyrics"):
        raise OhError("This model does not take lyrics. Pick another with `oh models --kind music`.")
    if a.get("instrumental") and not m.get("instrumental"):
        raise OhError("This model cannot make an instrumental. Pick another with `oh models --kind music`.")
    body = {"model": model, "prompt": a["prompt"]}
    for field in ("lyrics", "title", "style", "vocal_gender"):
        if a.get(field):
            body[field] = a[field]
    if a.get("instrumental"):
        body["instrumental"] = True
    if a.get("duration"):
        body["duration"] = a["duration"]
    secs = a.get("duration") or (m.get("duration") or [0, 0])[0] or 60
    price = round(m["usd_per_minute"] * secs / 60, 4) if m.get("usd_per_minute") else m.get("usd_per_song")
    return {"path": "/studio/api/music/generate", "body": body, "price": price, "prefix": "music:"}


def clone_voice(a: dict, out: str, confirm=None) -> dict:
    if a.get("i_have_the_rights") is not True:
        raise OhError("Only clone a voice you have the right to use. Confirm with --i-have-the-rights (i_have_the_rights).")
    price = call("GET", "/studio/api/voices/clone-price").get("usd")
    if price is not None and price > MAX_COST:
        raise OhError(f"Cloning a voice costs ${price:.2f}, above your limit of ${MAX_COST:.2f}. Raise OH_MAX_COST_USD to allow it.")
    if confirm and not confirm("voice cloning", price):
        raise OhError("Cancelled. Nothing was charged.")
    file = Path(a["sample"]).expanduser()
    if not file.is_file():
        raise OhError(f"File not found: {a['sample']}")
    key = call("POST", "/studio/api/voices/upload", form=(file.name, file.read_bytes(),
                                                          mimetypes.guess_type(file.name)[0] or "audio/mpeg"))["key"]
    made = call("POST", "/studio/api/voices", {"name": a["name"], "sample_key": key})
    return {"voice": f"cloned:{made['id']}", "name": made["name"], "price_usd": price}


def F(name, help, type="string", **kw) -> dict:
    return {"name": name, "help": help, "type": type, **kw}


MODEL = F("model", "a name from `oh models`; default: the cheapest that fits")
RES = F("resolution", "for example 720p")
VIDEO_IN = F("video", "a video file or link", pos=True, required=True)
TOOLS = {
    "generate_image": dict(cli="image", kind="images", build=build_image, about=(
        "Make one or more pictures (text to image), or edit pictures when reference_images are given. Costs money on the "
        "user's API key. Saves files and returns their paths."), fields=[
        F("prompt", "what to make", pos=True, required=True), MODEL,
        F("aspect_ratio", "for example 1:1, 16:9, 9:16"), RES,
        F("n", "how many (1-4 over MCP)", "integer", default=1),
        F("reference_images", "pictures to edit or use as references", "array", flag="ref")]),
    "upscale_image": dict(cli="upscale-image", kind="images", build=build_upscale_image, about=(
        "Make a picture sharper and bigger. Costs money on the user's API key."), fields=[
        F("image", "a picture file or link", pos=True, required=True), MODEL]),
    "generate_video": dict(cli="video", kind="job", build=build_video, about=(
        "Make a video (text to video, or animate a start_image). Costs money on the user's API key; refused above "
        "OH_MAX_COST_USD. Waits up to wait_secs, then returns an id for check_video."), fields=[
        F("prompt", "what to make", pos=True, required=True), MODEL,
        F("duration", "seconds", "number"), F("aspect_ratio", "for example 16:9, 9:16"), RES,
        F("start_image", "a picture to animate", flag="image")]),
    "edit_video": dict(cli="edit-video", kind="job", build=build_edit_video, about=(
        "Change a video you already have by describing the change; reference photos can bring in a person or object."), fields=[
        VIDEO_IN, F("prompt", "the change you want", pos=True),
        F("model", f"a name from `oh models`; default: {EDIT_DEFAULT}, or {EDIT_PHOTO_DEFAULT} with photos"), RES,
        F("photos", "reference photos", "array", flag="photo")]),
    "extend_video": dict(cli="extend-video", kind="job", build=build_extend_video, about=(
        "Continue a video: describe what happens next."), fields=[
        VIDEO_IN, F("prompt", "what happens next", pos=True, required=True), MODEL,
        F("duration", "seconds to add (the model has a range)", "number"), RES]),
    "upscale_video": dict(cli="upscale-video", kind="job", build=build_upscale_video, about=(
        "Make a video sharper and bigger."), fields=[
        VIDEO_IN, MODEL, F("resolution", "target size, for example 1080p, 2k, 4k"), F("preset", "the model's preset, if it has any")]),
    "motion_control": dict(cli="motion-control", kind="job", build=build_motion, about=(
        "A person in a photo performs the moves of a video (motion transfer)."), fields=[
        F("video", "the video whose motion to copy", pos=True, required=True),
        F("image", "the photo of the person", pos=True, required=True), MODEL,
        F("orientation", "which one decides the framing: video or image", enum=["video", "image"], default="video")]),
    "remix_video": dict(cli="remix", kind="job", build=build_remix, about=(
        "Put the person or object from your photos into a video (mode transfer keeps the clip's motion, swap replaces who "
        "is in it)."), fields=[
        VIDEO_IN, F("images", "photos of the person or object", "array", pos=True, required=True),
        F("mode", "transfer or swap", enum=["transfer", "swap"], default="transfer"), MODEL,
        F("prompt", "extra instructions"), RES]),
    "lip_sync": dict(cli="lip-sync", kind="job", build=build_lip_sync, about=(
        "Make a photo talk (image), or dub a video with new speech (video). The speech is a file or typed text."), fields=[
        F("image", "a portrait photo"), F("video", "a video to dub"), F("audio", "a speech file"),
        F("text", "words to say (made into speech)"), F("voice", "voice for text, default alloy"), MODEL,
        F("prompt", "optional, for some models")]),
    "text_to_speech": dict(cli="speech", kind="audio", run=run_speech, about=(
        "Text to speech. Pick a voice from list_models kind speech (or a cloned one). Costs a little on the user's API key."),
        fields=[F("text", "the words to say", pos=True, required=True),
                F("voice", "a voice id or name from `oh voices` (default alloy)")]),
    "generate_music": dict(cli="music", kind="job", build=build_music, about=(
        "Make a song from a description, with or without lyrics. Costs money on the user's API key; refused above "
        "OH_MAX_COST_USD. Waits up to wait_secs, then returns an id for check_video."), fields=[
        F("prompt", "genre, mood and instruments, or what the song is about", pos=True, required=True),
        F("model", "a name from `oh models --kind music`; default: the app's (Suno V5.5)"),
        F("lyrics", "the words to sing (models that take lyrics)"), F("instrumental", "no vocals", "boolean"),
        F("duration", "length in seconds, for the models that have a range", "integer"),
        F("title", "song title (Suno models)"), F("style", "style tags (Suno models)"),
        F("vocal_gender", "m or f (Suno models)", enum=["m", "f"])]),
    "change_voice": dict(paid=True, cli="change-voice", kind="audio", run=run_change_voice, about=(
        "Say a recording in another voice (voice changer). Costs money on the user's API key, by the minute."), fields=[
        F("audio", "a recording on this computer", pos=True, required=True),
        F("voice", "a voice id from `oh models --kind voice-changer`"), F("model", "a model name; default: the app's")]),
    "clone_voice": dict(paid=True, cli="clone-voice", kind="audio", run=clone_voice, about=(
        "Clone a voice from a sample so text to speech can use it. A paid service: the price is charged even if the voice is "
        "never used. Only clone a voice you have the right to use."), fields=[
        F("sample", "a clear recording of the voice (30 seconds or more)", pos=True, required=True),
        F("name", "what to call the voice", required=True),
        F("i_have_the_rights", "confirm you have the right to use this voice", "boolean", flag="i-have-the-rights")]),
    "face_swap": dict(cli="face-swap", kind="job", build=build_face_swap, about=(
        "Replace the face in a video. Only use a face you have the right to use."), fields=[
        VIDEO_IN, F("face", "a photo of the face", pos=True, required=True), MODEL,
        F("i_have_the_rights", "confirm you have the right to use this face", "boolean", flag="i-have-the-rights")]),
}


def run_tool(name: str, a: dict, out: str = ".", wait: float = WAIT_SECS, confirm=None, say=None) -> dict:
    """Run one tool. A picture comes back finished; a job is waited for up to `wait` seconds."""
    spec = TOOLS[name]
    if spec["kind"] == "audio":
        return spec["run"](a, out, confirm)
    plan = spec["build"](a)
    if spec["kind"] == "images":
        made = call("POST", "/studio/api/generate/image", plan["body"])["data"]
        return {"files": [str(download(item["url"], Path(out).expanduser())) for item in made],
                "urls": [ORIGIN + item["url"] for item in made]}
    job = start_job(plan["path"], plan["body"], plan.get("query"), confirm, plan.get("price"), plan.get("prefix", ""))
    if say:
        say(job)
    result = wait_video(job["id"], out, wait) if wait > 0 else {"id": job["id"], "status": "running"}
    return {**result, "price_usd": job["price"], "model": job["model"]}


# ── command line ─────────────────────────────────────────────────────────────────────────
def show(value, as_json: bool) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False) if as_json else value)


def cmd_models(a) -> None:
    rows = list_models(a.kind, a.search, a.limit)
    if a.json:
        return show(rows, True)
    for r in rows:
        print(f"{r['model']:<52} {str(r.get('price') or ''):<22} {', '.join(r.get('modes') or [r.get('name') or ''])}")
    print(f"\n{len(rows)} shown. Use a model name with --model.", file=sys.stderr)


def cmd_voices(a) -> None:
    rows = list_models("speech", a.search, 1000)
    if a.json:
        return show(rows, True)
    for r in rows:
        print(f"{r['model']:<34} {r['name']:<28} {r['by']}")
    print(f"\n{len(rows)} voices. Use one with `oh speech TEXT --voice ID`.", file=sys.stderr)


def cmd_status(a) -> None:
    show(video_status(a.id, a.out), a.json)


def cmd_history(a) -> None:
    rows = history(a.limit, a.tool)
    if a.json:
        return show(rows, True)
    for r in rows:
        state = "running" if r["running"] else ("failed: " + r["error"] if r["error"] else (r["files"][0] if r["files"] else "-"))
        print(f"{r['model'] or '':<40} {(r['prompt'] or '')[:40]:<42} {state}")


def cmd_tool(name: str, a) -> None:
    spec = TOOLS[name]
    values = {}
    for f in spec["fields"]:
        v = getattr(a, f["name"], None)
        if v not in (None, [], False):
            values[f["name"]] = v

    def ask(model: str, price) -> bool:
        if a.yes or a.json or not sys.stdin.isatty():
            return True
        what = f"up to ${price:.2f}" if price is not None else "an unquoted price"
        return input(f"Run {model} for {what}? [y/N] ").strip().lower() in ("y", "yes")

    def started(job: dict) -> None:
        price = f"${job['price']:.2f}" if job["price"] is not None else "price not quoted"
        print(f"Started {job['id']} ({job['model']}, {price}).", file=sys.stderr)

    result = run_tool(name, values, a.out, 0 if a.no_wait else a.timeout, ask, started)
    if result.get("status") == "running" and not a.no_wait:
        print(f"Still running. Check later with: python oh.py status {result['id']}", file=sys.stderr)
        show(result, a.json)
        sys.exit(3)
    if result.get("status") == "failed":
        raise OhError(result["error"])
    if a.json or a.no_wait:
        return show(result, True)
    show("\n".join(result.get("files") or [f"{result['voice']}  ({result['name']})"]), False)


def add_tool(sub, common, name: str) -> None:
    spec = TOOLS[name]
    p = sub.add_parser(spec["cli"], parents=[common], help=spec["about"].split(". ")[0].rstrip("."))
    for f in spec["fields"]:
        flag = "--" + (f.get("flag") or f["name"].replace("_", "-"))
        kind = f["type"]
        if f.get("pos"):
            p.add_argument(f["name"], help=f["help"], nargs=("+" if kind == "array" else None if f.get("required") else "?"))
        elif kind == "boolean":
            p.add_argument(flag, dest=f["name"], action="store_true", help=f["help"])
        elif kind == "array":
            p.add_argument(flag, dest=f["name"], action="append", help=f["help"] + " (repeat for more)")
        else:
            p.add_argument(flag, dest=f["name"], help=f["help"], choices=f.get("enum"),
                           type={"integer": int, "number": float}.get(kind, str), default=f.get("default"))
    if spec["kind"] == "job":
        p.add_argument("--no-wait", action="store_true", help="print the job id and stop")
        p.add_argument("--timeout", type=float, default=WAIT_SECS, help="seconds to wait for the result")
        p.add_argument("-y", "--yes", action="store_true", help="do not ask before starting")
    else:
        p.set_defaults(no_wait=False, timeout=0)
        if spec.get("paid"):
            p.add_argument("-y", "--yes", action="store_true", help="do not ask before starting")
        else:
            p.set_defaults(yes=True)
    p.set_defaults(run=lambda a, name=name: cmd_tool(name, a))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oh", description="Open Higgsfield from the terminal. See the top of oh.py for settings.")
    sub = p.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print JSON, for scripts and agents")
    common.add_argument("--out", default=".", help="folder to save results in (default: here)")

    for name in TOOLS:
        add_tool(sub, common, name)
    m = sub.add_parser("models", parents=[common], help="list models and their prices")
    m.add_argument("--kind", choices=KINDS, default="video")
    m.add_argument("--search", default="", help="words that must appear in the name")
    m.add_argument("--limit", type=int, default=40)
    m.set_defaults(run=cmd_models)
    v = sub.add_parser("voices", parents=[common], help="voices for text to speech, yours included")
    v.add_argument("--search", default="", help="words that must appear in the name")
    v.set_defaults(run=cmd_voices)
    s = sub.add_parser("status", parents=[common], help="check a video that was still running")
    s.add_argument("id")
    s.set_defaults(run=cmd_status)
    h = sub.add_parser("history", parents=[common], help="your latest creations")
    h.add_argument("--limit", type=int, default=10)
    h.add_argument("--tool", default="", help="only one tool, for example clipping or lip_sync")
    h.set_defaults(run=cmd_history)
    sub.add_parser("mcp", help="run an MCP server on stdin and stdout").set_defaults(run=None)
    return p


# ── MCP server ───────────────────────────────────────────────────────────────────────────
def tool_schema(name: str) -> dict:
    spec = TOOLS[name]
    props, required = {}, []
    for f in spec["fields"]:
        prop = {"type": f["type"], "description": f["help"]}
        if f["type"] == "array":
            prop["items"] = {"type": "string"}
        if f.get("enum"):
            prop["enum"] = f["enum"]
        props[f["name"]] = prop
        if f.get("required"):
            required.append(f["name"])
    if spec["kind"] == "job":
        props["wait_secs"] = {"type": "number", "description": "seconds to wait for the result (default 50); then an id comes back"}
    props["save_dir"] = {"type": "string", "description": "folder for the files (default: the server's folder)"}
    return {"name": name, "description": spec["about"] + " Files are paths on this computer, or links.",
            "inputSchema": {"type": "object", "properties": props, **({"required": required} if required else {})}}


TOOL_LIST = [tool_schema(n) for n in TOOLS] + [
    {"name": "check_video", "description": "Collect a video or other job that was not ready yet, by its id.",
     "inputSchema": {"type": "object", "required": ["id"], "properties": {"id": {"type": "string"}, "save_dir": {"type": "string"}}}},
    {"name": "list_models", "description": "Models you can use, with prices; `model` is the name to pass to a tool.",
     "inputSchema": {"type": "object", "properties": {
         "kind": {"type": "string", "enum": list(KINDS), "default": "video"},
         "search": {"type": "string", "description": "Words in the model name, for example kling"},
         "limit": {"type": "integer", "default": 20}}}},
    {"name": "recent_creations", "description": "The user's latest creations in their Open Higgsfield library.",
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 10}}}},
]


def mcp_call(name: str, a: dict) -> list[dict]:
    """The reply content of one tool call (MCP content blocks)."""
    def text(value) -> list[dict]:
        return [{"type": "text", "text": value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False)}]

    out = a.get("save_dir") or "."
    if name in TOOLS:
        if name == "generate_image":
            a = {**a, "n": min(int(a.get("n") or 1), 4)}
        result = run_tool(name, a, out, float(a.get("wait_secs") or 50))
        if TOOLS[name]["kind"] == "images":
            blocks = [{"type": "image", "data": base64.b64encode(Path(f).read_bytes()).decode(),
                       "mimeType": mimetypes.guess_type(f)[0] or "image/png"} for f in result["files"]]
            return blocks + text("Saved:\n" + "\n".join(result["files"]))
        return text(result)
    if name == "check_video":
        return text(video_status(a["id"], out))
    if name == "list_models":
        return text(list_models(a.get("kind") or "video", a.get("search") or "", int(a.get("limit") or 20)))
    if name == "recent_creations":
        return text(history(int(a.get("limit") or 10)))
    raise OhError(f"Unknown tool: {name}")


def serve_mcp() -> None:
    """Newline-delimited JSON-RPC on stdin and stdout (the MCP stdio transport). Logs go to stderr."""
    def send(message: dict) -> None:
        sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            continue
        method, ident = request.get("method"), request.get("id")
        if ident is None:                       # a notification: no answer
            continue
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": ident, "result": {
                "protocolVersion": (request.get("params") or {}).get("protocolVersion") or "2024-11-05",
                "capabilities": {"tools": {}}, "serverInfo": {"name": "open-higgsfield", "version": "1.2.0"}}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": ident, "result": {"tools": TOOL_LIST}})
        elif method == "tools/call":
            params = request.get("params") or {}
            try:
                result = {"content": mcp_call(params.get("name", ""), params.get("arguments") or {})}
            except OhError as exc:
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
            except KeyError as exc:
                result = {"content": [{"type": "text", "text": f"Missing argument: {exc.args[0]}"}], "isError": True}
            except (ValueError, TypeError) as exc:
                result = {"content": [{"type": "text", "text": f"Bad arguments: {exc}"}], "isError": True}
            send({"jsonrpc": "2.0", "id": ident, "result": result})
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": ident, "result": {}})
        else:
            send({"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "mcp":
        return serve_mcp()
    try:
        args.run(args)
    except OhError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
