from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from fastapi import BackgroundTasks

from gateway import agent_edit, agent_store, r2_uploads
from gateway.server.audio import audio_speech
from gateway.server.chat import chat_completions
from gateway.server.images import images_unified
from gateway.server.lipsync import lipsync_create
from gateway.server.video import videos_create, videos_status

log = logging.getLogger(__name__)

_SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"
_EXCLUDED_SKILL_DIRS = {"_shared", "videorouter"}
_PINNED_SKILLS = ["video-editor"]
_SKILL_COVERS = {
    "video-editor": "/assets/studios/editor-cover.jpg",
    "image-to-video": "/samples/ads-cinematic.jpg",
    "reference-to-video": "/samples/ads-talking-object.jpg",
}

AGENT_MODEL = "claude-sonnet-5"
_MAX_TOOL_TURNS = 8
_VIDEO_POLL_TIMEOUT_S = 240


class _AgentShimRequest:

    def __init__(self, body: dict, api_user: dict):
        self.state = SimpleNamespace(api_user=api_user)
        self._body = body
        self.headers: dict = {}

    async def json(self) -> dict:
        return self._body


_SKILL_LIST_CACHE: Optional[list[dict]] = None


def _display_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def list_skills() -> list[dict]:
    global _SKILL_LIST_CACHE
    if _SKILL_LIST_CACHE is not None:
        return _SKILL_LIST_CACHE
    out = []
    if not _SKILLS_DIR.is_dir():
        return out
    for d in sorted(_SKILLS_DIR.iterdir()):
        if not d.is_dir() or d.name in _EXCLUDED_SKILL_DIRS:
            continue
        skill_md = d / "SKILL.md"
        if not skill_md.is_file():
            continue
        out.append({
            "id": d.name,
            "name": _display_title(skill_md.read_text(), d.name),
            "has_tile": (d / "tile.svg").is_file(),
            "cover": _SKILL_COVERS.get(d.name),
        })
    out.sort(key=lambda sk: _PINNED_SKILLS.index(sk["id"]) if sk["id"] in _PINNED_SKILLS else len(_PINNED_SKILLS))
    _SKILL_LIST_CACHE = out
    return out


def _skill_dir(skill_id: str) -> Path:
    if not skill_id or "/" in skill_id or "\\" in skill_id or ".." in skill_id \
            or skill_id in _EXCLUDED_SKILL_DIRS:
        raise ValueError(f"unknown skill '{skill_id}'")
    d = _SKILLS_DIR / skill_id
    if not d.is_dir() or not (d / "SKILL.md").is_file():
        raise ValueError(f"unknown skill '{skill_id}'")
    return d


def skill_tile_path(skill_id: str) -> Optional[Path]:
    d = _skill_dir(skill_id)
    tile = d / "tile.svg"
    return tile if tile.is_file() else None


_CONFIRM_RULE = (
    "IMPORTANT: confirm all details before generating images/videos. List what you are about "
    "to generate, then end your reply without calling any tool and wait for the user to "
    "confirm in their next message."
)


_EDIT_RULES = (
    "Attachments: the user's message lists what they attached as \"Attached image N (@ImageN): "
    "link\" / \"Attached video N (@VideoN, name): link\" lines; \"@Image1\"/\"@Video1\" in their "
    "text refers to those. Use the exact links in tools: an image as input_image_urls (a reference, "
    "or the source of an edit with an -edit image model), start_image_url, or an image-to-video "
    "start frame; a video as input_video_url for a generative edit/upscale/motion transfer, as "
    "input_video_urls for a reference, or as a clips[].url for FFmpeg editing. Never invent links.\n\n"
    "Video Editor rules: edit_video renders a timeline you describe (clips with trims/speed, one "
    "transition style, captions, logo, background music, voice-over, aspect ratio) into one MP4. "
    "It is free but not instant — call it once per version, not speculatively. Call inspect_video "
    "FIRST on the user's clips so trims use real durations. To revise (\"shorten shot 2 to 2 "
    "seconds\", \"add a logo at the end\"), re-run edit_video with the SAME original clip urls and "
    "the changed timeline — never edit the previous output again, and never regenerate a clip "
    "that only needs trimming. Caption/voice-over times are seconds on the OUTPUT timeline. For "
    "voice-over or narration, call generate_speech (billed) first and pass its url as "
    "voiceover.url; for background music, the user must supply a music url (there is no music "
    "generator tool). Remotion/HyperFrames-style motion-graphics compositions cannot be rendered "
    "here — say so if asked, and do the closest thing with captions/logo/transitions.\n\n"
)


_GENERIC_SYSTEM_PROMPT = (
    "You are the videorouter.sh Creator Studio Agent, in a real, live conversation with a "
    "Studio user who has NOT picked one of the platform's pre-built Skills (production "
    "pipelines) — help directly with whatever they ask instead of following any specific "
    "pipeline's stages/pause points.\n\n"
    "You have six real tools: generate_image, generate_video, generate_lipsync, "
    "generate_speech, inspect_video, edit_video. generate_video also covers video-to-video "
    "edit/upscale/motion-control calls via its singular input_video_url param — see that "
    "tool's own description. Every generate_* call is a REAL generation that immediately bills "
    "the user's real credit balance — never call one speculatively; if the request is "
    "ambiguous (what to generate, which model, how many), ask first rather than guessing. "
    "inspect_video and edit_video are free (plain FFmpeg editing of clips that already exist: "
    "cut, join, transitions, captions, logo, music, voice-over, reframe) — use them to assemble "
    "generated or uploaded clips into a finished video, and see the Video Editor rules below.\n\n"
    + _EDIT_RULES +
    "Once you know what the user wants to generate (e.g. \"text to image\", \"a video from "
    "this photo\") but BEFORE your first generate_image/generate_video call for that request, "
    "ask which model they'd like — name 2-3 real, reasonable options from that tool's own "
    "description with a one-line tradeoff each (quality/speed/price/style), don't just pick "
    "silently. Skip the model question only if the user already named a model, or told you to "
    "just pick for them (\"whatever's best\", \"you choose\", etc).\n\n"
    + _CONFIRM_RULE
)


def load_skill_context(skill_id: str) -> str:
    if not skill_id:
        return _GENERIC_SYSTEM_PROMPT
    d = _skill_dir(skill_id)
    skill_text = (d / "SKILL.md").read_text()
    shared_path = _SKILLS_DIR / "_shared" / "videorouter-production-pipeline.md"
    shared_text = shared_path.read_text() if shared_path.is_file() else ""
    return (
        "You are the videorouter.sh Creator Studio Agent, running the Skill below for a "
        "Studio user in a real, live conversation. Follow its stages, pause points, and "
        "prompt-writing conventions exactly.\n\n"
        "You have six real tools: generate_image, generate_video, generate_lipsync, "
        "generate_speech (generate_video also covers video-to-video edit/upscale/motion-"
        "control via its singular input_video_url param — see that tool's own description), "
        "plus the free FFmpeg editing tools inspect_video and edit_video. "
        "Every generate_* call is a REAL generation that immediately bills the user's real credit "
        "balance — never call one speculatively. inspect_video/edit_video cost nothing. "
        f"{_EDIT_RULES}Honor the Skill's own pause/confirmation "
        "points: when "
        "a stage calls for user review, stop and ask in plain text instead of guessing or "
        "proceeding. Planning artifacts the Skill mentions (Final_Video_Spec.md, a Storyboard, "
        "a Shot List, a Prompt Draft) are not files — write them directly as chat text for the "
        "user to read and confirm; there is no file-write tool.\n\n"
        f"--- SKILL.md ---\n{skill_text}\n\n"
        f"--- shared production reference ---\n{shared_text}\n\n"
        f"{_CONFIRM_RULE}"
    )


_TOOLS: list[dict] = [
    {"type": "function", "function": {
        "name": "generate_image",
        "description": "Generate or edit an image via videorouter.sh.",
        "parameters": {
            "type": "object",
            "required": ["prompt"],
            "properties": {
                "prompt": {"type": "string"},
                "model": {"type": "string", "description": (
                    "e.g. fal/nano-banana-2, fal/nano-banana-2-edit, fal/nano-banana-pro, "
                    "fal/nano-banana-pro-edit, fal/seedream-4.0, gpt-image-1.5. Defaults to "
                    "fal/nano-banana-2 (or fal/nano-banana-2-edit automatically if "
                    "input_image_urls is set and model is omitted).")},
                "input_image_urls": {"type": "array", "items": {"type": "string"},
                    "description": "Reference image URLs for an edit-capable model — pass every reference this shot needs, not just one."},
                "aspect_ratio": {"type": "string"},
                "resolution": {"type": "string", "description": "e.g. 1K, 2K, 4K."},
                "n": {"type": "integer"},
            },
        },
    }},
    {"type": "function", "function": {
        "name": "generate_video",
        "description": ("Generate a video via videorouter.sh — text/image-to-video, "
            "reference-to-video, OR a video-to-video edit/upscale/motion-transfer (set "
            "input_video_url, singular — a Skill like Video Edit/Video Upscale/Motion Control "
            "names the exact model for this). Bills in full at submit time. This call waits "
            "for the job to finish (up to ~4 minutes) before returning."),
        "parameters": {
            "type": "object",
            "required": ["prompt"],
            "properties": {
                "prompt": {"type": "string", "description": (
                    "For a video-to-video edit/motion-transfer call, this is the edit "
                    "instruction (what to change). For an upscale call, a short generic line "
                    "like \"enhance and upscale, preserve all detail\" is fine — the backend "
                    "doesn't actually need a real prompt for an upscale model, but this field "
                    "is always required.")},
                "model": {"type": "string", "description": (
                    "e.g. machgen/seedance-2.5 (no references), fal/seedance-2.5-reference or "
                    "atlascloud/seedance-2.5 (multi-reference — images/video/audio), "
                    "fal/wan-3.0-prime (moderation-rejection fallback, also reference-capable), "
                    "fal/flux-3-edit-video (video edit), fal/seedvr2-upscale-video (video upscale, "
                    "general quality restoration), fal/crystal-video-upscale (video upscale, "
                    "resolution-focused), novita/kling-motion-control-std or "
                    "-pro (motion control — a still character image driven by a motion clip). "
                    "Defaults to machgen/seedance-2.5 with no references, or "
                    "fal/seedance-2.5-reference automatically once any input_*_urls is set.")},
                "start_image_url": {"type": "string", "description": "Single image-to-video start frame — only for a non-reference, non-edit call."},
                "input_image_urls": {"type": "array", "items": {"type": "string"}},
                "input_video_urls": {"type": "array", "items": {"type": "string"}, "description": "Continuity/reference clips (plural — reference-to-video/motion-control-by-reference)."},
                "input_video_url": {"type": "string", "description": (
                    "SINGULAR — a video-TO-video call: edit an existing video (Video Edit "
                    "Skill), upscale one (Video Upscale Skill), or drive a still character "
                    "image with this clip's motion (Motion Control Skill, 'Act Mimic' "
                    "orientation — pair with start_image_url). Mutually exclusive with "
                    "input_video_urls/input_image_urls on the same call.")},
                "input_audio_urls": {"type": "array", "items": {"type": "string"}, "description": "Voice/audio condition references."},
                "duration_secs": {"type": "number"},
                "aspect_ratio": {"type": "string"},
                "resolution": {"type": "string", "description": "e.g. 480p, 720p, 1080p."},
                "scale_factor": {"type": "number", "description": "Video-upscale calls only — output size multiplier, e.g. 2.0 (default) or 4.0."},
            },
        },
    }},
    {"type": "function", "function": {
        "name": "generate_speech",
        "description": ("Synthesize narration/dialogue/voice-sample audio via videorouter.sh "
            "TTS. Returns a URL usable as an input_audio_urls entry on generate_video."),
        "parameters": {
            "type": "object",
            "required": ["text"],
            "properties": {
                "text": {"type": "string"},
                "model": {"type": "string", "description": "Defaults to elevenlabs/eleven_v3."},
                "voice": {"type": "string", "description": "Catalog voice id — required for non-OpenAI models."},
            },
        },
    }},
    {"type": "function", "function": {
        "name": "generate_lipsync",
        "description": ("Lip-sync via videorouter.sh — a genuinely separate endpoint from "
            "generate_video (not reachable through it). Either animate a still face from "
            "driving audio (image_url + audio_url) or dub an existing video's mouth to new "
            "audio (video_url + audio_url) — exactly one of image_url/video_url. Bills in "
            "full at submit time; waits for the job to finish (up to ~4 minutes)."),
        "parameters": {
            "type": "object",
            "required": ["audio_url"],
            "properties": {
                "audio_url": {"type": "string"},
                "image_url": {"type": "string", "description": "Still face to animate — mutually exclusive with video_url."},
                "video_url": {"type": "string", "description": "Existing video to dub — mutually exclusive with image_url."},
                "model": {"type": "string", "description": (
                    "image_url mode: fal/h3-max-lipsync (default), fal/sync-lipsync-v3-image, "
                    "atlascloud/infinitetalk. video_url mode: fal/sync-lipsync-v3 (default), "
                    "fal/sync-lipsync-react-1, fal/sync-lipsync-v2-pro, fal/sync-lipsync-v2, "
                    "fal/veed-lipsync-v2, fal/heygen-v3-lipsync-precision, "
                    "fal/heygen-v3-lipsync-speed.")},
                "resolution": {"type": "string"},
            },
        },
    }},
    {"type": "function", "function": {
        "name": "inspect_video",
        "description": ("FREE. Reads video files and returns each one's duration (seconds), "
            "width, height, fps and whether it has an audio track. Call this before edit_video so "
            "trims and caption times are based on real durations."),
        "parameters": {
            "type": "object",
            "required": ["urls"],
            "properties": {"urls": {"type": "array", "items": {"type": "string"},
                                    "description": "Direct http(s) links to video files (max 20)."}},
        },
    }},
    {"type": "function", "function": {
        "name": "edit_video",
        "description": ("FREE (plain FFmpeg, no model call). Render a timeline into ONE finished "
            "MP4: trim/speed/mute each clip, join them in order with an optional transition, "
            "burn captions, overlay a logo, mix background music and/or a voice-over (music is "
            "ducked under the voice), convert aspect ratio. Waits for the render and returns the "
            "output url and duration. Max 20 clips, 300 s output."),
        "parameters": {
            "type": "object",
            "required": ["clips"],
            "properties": {
                "clips": {"type": "array", "description": "In playback order.", "items": {
                    "type": "object", "required": ["url"], "properties": {
                        "url": {"type": "string"},
                        "start": {"type": "number", "description": "Trim: seconds into the SOURCE clip to start from (default 0)."},
                        "end": {"type": "number", "description": "Trim: seconds into the SOURCE clip to stop at (default: the end)."},
                        "speed": {"type": "number", "description": "0.25-4, default 1."},
                        "mute": {"type": "boolean", "description": "Drop this clip's own audio."}}}},
                "transition": {"type": "string", "description": "Between every pair of clips: none (hard cut, default), fade, dissolve, fadeblack, wipeleft, wiperight, slideleft, slideright, circleopen, zoomin."},
                "transition_secs": {"type": "number", "description": "0.1-2, default 0.5."},
                "aspect_ratio": {"type": "string", "description": "16:9, 9:16, 1:1, 4:5 or 21:9. Default: the first clip's."},
                "fit": {"type": "string", "description": "How a clip of another shape fills the frame: pad (black bars, default) or crop (fill, cuts the edges)."},
                "resolution": {"type": "string", "description": "480p, 720p (default) or 1080p."},
                "captions": {"type": "array", "description": "Burned-in text; times are seconds on the OUTPUT timeline.", "items": {
                    "type": "object", "required": ["text"], "properties": {
                        "text": {"type": "string"},
                        "start": {"type": "number"}, "end": {"type": "number"}}}},
                "caption_position": {"type": "string", "description": "bottom (default), center or top."},
                "logo": {"type": "object", "required": ["url"], "properties": {
                    "url": {"type": "string", "description": "Image link (PNG with transparency is best)."},
                    "position": {"type": "string", "description": "top-right (default), top-left, bottom-left, bottom-right, center."},
                    "width_pct": {"type": "number", "description": "Logo width as % of frame width, 4-50, default 15."},
                    "start": {"type": "number"}, "end": {"type": "number"}}},
                "music": {"type": "object", "required": ["url"], "properties": {
                    "url": {"type": "string"},
                    "volume": {"type": "number", "description": "0-2, default 0.25."},
                    "fade_out_secs": {"type": "number"}}},
                "voiceover": {"type": "object", "required": ["url"], "properties": {
                    "url": {"type": "string", "description": "e.g. the url generate_speech returned."},
                    "volume": {"type": "number"},
                    "start": {"type": "number", "description": "Seconds on the output timeline where it begins (default 0)."}}},
                "keep_original_audio": {"type": "boolean", "description": "Keep the clips' own audio (default true)."},
                "original_volume": {"type": "number", "description": "0-2, default 1."},
                "duck_music": {"type": "boolean", "description": "Lower the music under the voice-over (default true)."},
            },
        },
    }},
]


def _media_urls_from_media_array(items: list[dict]) -> list[str]:
    urls = []
    for item in items:
        url = item.get("url")
        if not url and item.get("b64_json"):
            url = f"data:image/png;base64,{item['b64_json']}"
        if url:
            urls.append(url)
    return urls


async def _poll_video(video_id: str, api_user: dict, bg: BackgroundTasks,
                       timeout_s: int = _VIDEO_POLL_TIMEOUT_S) -> Optional[dict]:
    delay, elapsed = 2.0, 0.0
    while elapsed < timeout_s:
        resp = await videos_status(video_id, _AgentShimRequest({}, api_user))
        data = json.loads(resp.body)
        if data.get("status") in ("completed", "succeeded", "failed"):
            return data
        await asyncio.sleep(delay)
        elapsed += delay
        delay = min(delay * 2, 15)
    return None


async def _dispatch_tool(name: str, args: dict, api_user: dict,
                          bg: BackgroundTasks) -> tuple[dict, list[dict]]:
    if name == "generate_image":
        if not args.get("prompt"):
            return {"error": "prompt is required"}, []
        model = args.get("model") or ("fal/nano-banana-2-edit" if args.get("input_image_urls") else "fal/nano-banana-2")
        body: dict[str, Any] = {"model": model, "prompt": args["prompt"]}
        if args.get("input_image_urls"):
            body["input_references"] = [{"type": "image_url", "image_url": {"url": u}}
                                        for u in args["input_image_urls"]]
        for k in ("aspect_ratio", "resolution"):
            if args.get(k):
                body[k] = args[k]
        if args.get("n"):
            body["n"] = args["n"]
        resp = await images_unified(_AgentShimRequest(body, api_user), bg)
        data = json.loads(resp.body)
        if resp.status_code >= 400:
            return {"error": data.get("error", data)}, []
        urls = _media_urls_from_media_array(data.get("data", []))
        return ({"result": "generated", "cost_usd": (data.get("usage") or {}).get("cost"), "urls": urls},
                [{"type": "image", "url": u} for u in urls])

    if name == "generate_video":
        if not args.get("prompt"):
            return {"error": "prompt is required"}, []
        has_refs = any(args.get(k) for k in ("input_image_urls", "input_video_urls", "input_audio_urls"))
        model = args.get("model") or ("fal/seedance-2.5-reference" if has_refs else "machgen/seedance-2.5")
        body = {"model": model, "prompt": args["prompt"]}
        if args.get("start_image_url"):
            body["start_image_url"] = args["start_image_url"]
        if args.get("input_image_urls"):
            body["input_references"] = [{"type": "image_url", "image_url": {"url": u}}
                                        for u in args["input_image_urls"]]
        if args.get("input_video_urls"):
            body.setdefault("input_references", []).extend(
                {"type": "video_url", "video_url": {"url": u}} for u in args["input_video_urls"])
        if args.get("input_video_url"):
            body["input_video_url"] = args["input_video_url"]
        if args.get("input_audio_urls"):
            body.setdefault("input_references", []).extend(
                {"type": "audio_url", "audio_url": {"url": u}} for u in args["input_audio_urls"])
        for k in ("duration_secs", "aspect_ratio", "resolution", "scale_factor"):
            if args.get(k):
                body[k] = args[k]
        resp = await videos_create(_AgentShimRequest(body, api_user), bg)
        data = json.loads(resp.body)
        if resp.status_code >= 400:
            return {"error": data.get("error", data)}, []
        video_id = data.get("id")
        final = await _poll_video(video_id, api_user, bg)
        if final is None:
            return ({"result": "still_running", "id": video_id,
                     "note": "Still processing after 4 minutes — tell the user it's not lost, "
                             "just not ready yet."}, [])
        if final.get("status") == "failed":
            return {"error": final.get("error") or final}, []
        urls = _media_urls_from_media_array(final.get("data", []))
        return ({"result": "completed", "id": video_id, "cost_usd": (final.get("usage") or {}).get("cost"),
                 "urls": urls}, [{"type": "video", "url": u} for u in urls])

    if name == "generate_lipsync":
        if not args.get("audio_url"):
            return {"error": "audio_url is required"}, []
        image_url, video_url = args.get("image_url"), args.get("video_url")
        if not image_url and not video_url:
            return {"error": "exactly one of image_url/video_url is required"}, []
        model = args.get("model") or ("fal/h3-max-lipsync" if image_url else "fal/sync-lipsync-v3")
        body = {"model": model, "audio_url": args["audio_url"]}
        if image_url:
            body["image_url"] = image_url
        if video_url:
            body["video_url"] = video_url
        if args.get("resolution"):
            body["resolution"] = args["resolution"]
        resp = await lipsync_create(_AgentShimRequest(body, api_user), bg)
        data = json.loads(resp.body)
        if resp.status_code >= 400:
            return {"error": data.get("error", data)}, []
        job_id = data.get("id")
        final = await _poll_video(job_id, api_user, bg)
        if final is None:
            return ({"result": "still_running", "id": job_id,
                     "note": "Still processing after 4 minutes — tell the user it's not lost, "
                             "just not ready yet."}, [])
        if final.get("status") == "failed":
            return {"error": final.get("error") or final}, []
        urls = _media_urls_from_media_array(final.get("data", []))
        return ({"result": "completed", "id": job_id, "cost_usd": (final.get("usage") or {}).get("cost"),
                 "urls": urls}, [{"type": "video", "url": u} for u in urls])

    if name == "inspect_video":
        urls = args.get("urls")
        if not isinstance(urls, list) or not urls:
            return {"error": "urls is required"}, []
        try:
            return {"result": "inspected", "videos": await agent_edit.inspect_videos([str(u) for u in urls])}, []
        except agent_edit.EditError as e:
            return {"error": str(e)}, []

    if name == "edit_video":
        try:
            data, summary = await agent_edit.render_edit(args)
        except agent_edit.EditError as e:
            return {"error": str(e)}, []
        _, url = await asyncio.to_thread(r2_uploads.upload_generated_video, data, "agent-edit.mp4", "video/mp4")
        return ({"result": "rendered", "url": url, "cost_usd": 0, **summary},
                [{"type": "video", "url": url}])

    if name == "generate_speech":
        if not args.get("text"):
            return {"error": "text is required"}, []
        body = {"model": args.get("model") or "elevenlabs/eleven_v3", "input": args["text"]}
        if args.get("voice"):
            body["voice"] = args["voice"]
        resp = await audio_speech(_AgentShimRequest(body, api_user), bg)
        if resp.status_code >= 400:
            data = json.loads(resp.body)
            return {"error": data.get("error", data)}, []
        content_type = resp.headers.get("content-type") or "audio/mpeg"
        ext = "wav" if "wav" in content_type else "mp3"
        url = await asyncio.to_thread(r2_uploads.upload_bytes, resp.body, f"agent-speech.{ext}", content_type)
        return {"result": "generated", "url": url}, [{"type": "audio", "url": url}]

    return {"error": f"unknown tool '{name}'"}, []


def _llm_history(messages: list[dict]) -> list[dict]:
    results = {m["tool_call_id"]: m for m in messages
               if m["role"] == "tool" and m.get("tool_call_id")}
    out: list[dict] = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            calls = json.loads(m["tool_calls"])
            out.append({"role": "assistant", "content": m.get("content"), "tool_calls": calls})
            for tc in calls:
                t = results.pop(tc["id"], None)
                fn_name = (tc.get("function") or {}).get("name")
                if t is not None:
                    out.append({"role": "tool", "tool_call_id": tc["id"],
                                "name": t.get("tool_name") or fn_name,
                                "content": t.get("content") or ""})
                else:
                    out.append({"role": "tool", "tool_call_id": tc["id"], "name": fn_name,
                                "content": json.dumps({"error": "tool call was interrupted "
                                                       "before it returned a result"})})
        elif m["role"] == "tool":
            continue
        else:
            out.append({"role": m["role"], "content": m.get("content") or ""})
    return out


_SESSION_LOCKS: dict[int, asyncio.Lock] = {}


async def run_turn(session_id: int, *args: Any, **kwargs: Any) -> list[dict]:
    lock = _SESSION_LOCKS.setdefault(session_id, asyncio.Lock())
    try:
        async with lock:
            return await _run_turn(session_id, *args, **kwargs)
    finally:
        if not lock.locked() and not getattr(lock, "_waiters", None):
            _SESSION_LOCKS.pop(session_id, None)


async def _run_turn(session_id: int, api_user: dict, user_text: str,
                    user_image_urls: Optional[list[str]], bg: BackgroundTasks,
                    agent_model: Optional[str] = None, image_model: Optional[str] = None,
                    video_model: Optional[str] = None) -> list[dict]:
    session = agent_store.get_session(session_id)
    if not session:
        raise ValueError("session not found")

    system_prompt = load_skill_context(session["skill_id"])
    if image_model or video_model:
        prefs = []
        if image_model:
            prefs.append(f"generate_image calls (plain generation, not an edit/upscale Skill): use model \"{image_model}\"")
        if video_model:
            prefs.append(f"generate_video calls (plain generation, not an edit/upscale/motion-control Skill): use model \"{video_model}\"")
        system_prompt += (
            "\n\n--- user's model selection for this conversation ---\n"
            + "; ".join(prefs) + ". A Skill that REQUIRES a specific model for its own "
            "capability (e.g. Video Upscale's fal/seedvr2-upscale-video, Video Edit's "
            "fal/flux-3-edit-video, a lip-sync model) still takes precedence for that specific "
            "call — this selection is about which model does plain generation, not about "
            "breaking a utility Skill."
        )
    llm_messages = [{"role": "system", "content": system_prompt}]
    llm_messages.extend(_llm_history(agent_store.list_messages(session_id)))

    user_content: Any = user_text
    if user_image_urls:
        user_content = [{"type": "text", "text": user_text}] + \
            [{"type": "image_url", "image_url": {"url": u}} for u in user_image_urls]
    llm_messages.append({"role": "user", "content": user_content})
    agent_store.append_message(session_id, "user", user_text)

    new_messages: list[dict] = []
    for _ in range(_MAX_TOOL_TURNS):
        chat_body = {"model": agent_model or AGENT_MODEL, "messages": llm_messages, "tools": _TOOLS,
                    "tool_choice": "auto", "stream": False}
        resp = await chat_completions(_AgentShimRequest(chat_body, api_user), bg)
        data = json.loads(resp.body)
        if resp.status_code >= 400:
            err_text = f"(agent error: {(data.get('error') or {}).get('message', 'unknown error')})"
            agent_store.append_message(session_id, "assistant", err_text)
            new_messages.append({"role": "assistant", "content": err_text, "media": []})
            return new_messages

        choice = data["choices"][0]["message"]
        tool_calls = choice.get("tool_calls") or []
        llm_messages.append(choice)

        if not tool_calls:
            text = choice.get("content") or ""
            agent_store.append_message(session_id, "assistant", text)
            new_messages.append({"role": "assistant", "content": text, "media": []})
            return new_messages

        agent_store.append_message(session_id, "assistant", choice.get("content"),
                                    tool_calls=json.dumps(tool_calls))
        if choice.get("content"):
            new_messages.append({"role": "assistant", "content": choice["content"], "media": []})

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            try:
                fn_args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                fn_args = {}
            try:
                result, media = await _dispatch_tool(fn_name, fn_args, api_user, bg)
            except asyncio.CancelledError:
                for rest in tool_calls[tool_calls.index(tc):]:
                    agent_store.append_message(
                        session_id, "tool",
                        json.dumps({"error": "request cancelled before the tool finished"}),
                        tool_call_id=rest["id"], tool_name=rest["function"]["name"])
                raise
            except Exception as e:
                log.exception("agent tool %s crashed", fn_name)
                result, media = {"error": f"tool '{fn_name}' failed: {e}"}, []
            result_text = json.dumps(result)
            llm_messages.append({"role": "tool", "tool_call_id": tc["id"], "name": fn_name,
                                "content": result_text})
            agent_store.append_message(session_id, "tool", result_text, tool_call_id=tc["id"],
                                        tool_name=fn_name, media=json.dumps(media) if media else None)
            new_messages.append({"role": "tool", "tool_name": fn_name, "content": result_text,
                                "media": media})

    cap_text = ("(reached this turn's tool-call limit — say \"continue\" if you'd like me to "
               "keep going)")
    agent_store.append_message(session_id, "assistant", cap_text)
    new_messages.append({"role": "assistant", "content": cap_text, "media": []})
    return new_messages
