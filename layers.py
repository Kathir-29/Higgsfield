"""The Layers editor's AI tools (Edit text, Enhancer, Relight, Angles, AI fill of Expand) and its text detection.

The page sends option ids, never prompts: each tool's prompt is written here and the request goes out as an ordinary
image generation on one of the portrait models (the model creators' own rows, fail-over off).
"""

from __future__ import annotations

import json
import re
from typing import Any

import portrait

TEXT_MODEL = "google/gemini-3.8-flash"
MAX_TEXT_EDITS = 12
BACKGROUND_REMOVE_MODEL = "fal/bria-remove-background"
KEEP = ("Keep everything else exactly as it is: the person's identity, face shape, expression, pose, hair, clothing, "
        "objects, background and framing. Return only the edited image.")
ENHANCE = {
    "soft": "Retouch this photo for soft, smooth, even skin with a gentle healthy glow: remove blemishes and shine, "
            "keep it natural, not plastic.",
    "realistic": "Enhance this photo with natural, realistic skin: fine pores and subtle texture visible, even tone, "
                 "natural highlights and light retouching only.",
    "imperfect": "Enhance this photo with authentic, imperfect skin as in an unretouched close-up: visible pores, "
                 "freckles, fine lines, small blemishes and slightly uneven tone, plus natural detail and sharpness.",
}
QUICK_LIGHT = {
    "top": "directly above, pointing down", "front": "in front of the subject, from the camera's side, facing the subject",
    "right": "the right side of the picture", "left": "the left side of the picture",
    "back": "behind the subject, as a rim/back light that outlines the subject", "bottom": "below, pointing up",
}
LIGHT_QUALITY = {"soft": ("soft, diffused", "gentle, soft-edged shadows"), "hard": ("hard, direct", "crisp, well-defined shadows")}
DETECT_SYSTEM = (
    "You read the text in a picture. List every separate piece of readable text (a headline, a line, a label, a word on a "
    "sign), in reading order, copied exactly as written. For each give its position as a box [left, top, right, bottom] "
    "in whole numbers from 0 to 1000 (0,0 is the top-left of the picture). Skip text too small or blurred to read. "
    'Reply with JSON only: {"texts": [{"text": "...", "box": [l, t, r, b]}]}. If there is no text, {"texts": []}.')


def _num(v: Any, lo: float, hi: float, default: float = 0) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    return max(lo, min(hi, float(v)))


def _hex(v: Any) -> str:
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else "#FFFFFF"


def _light_direction(sent: dict) -> str:
    quick = sent.get("quick")
    if quick in QUICK_LIGHT:
        return QUICK_LIGHT[quick]
    x, y = _num(sent.get("x"), -100, 100), _num(sent.get("y"), -100, 100)
    horiz = "right" if x > 25 else "left" if x < -25 else ""
    vert = "above" if y > 25 else "below" if y < -25 else ""
    if not horiz and not vert:
        return QUICK_LIGHT["front"]
    return " and ".join(p for p in (f"the {horiz} side of the picture" if horiz else "", vert) if p)


def _relight(sent: dict) -> str:
    quality, shadows = LIGHT_QUALITY.get(sent.get("quality"), LIGHT_QUALITY["soft"])
    pct = int(_num(sent.get("brightness"), 0, 100, 50))
    strength = "very subtle" if pct < 20 else "gentle" if pct < 45 else "moderate" if pct < 65 else "strong" if pct < 85 else "intense"
    color = _hex(sent.get("color"))
    tint = "" if color.upper() == "#FFFFFF" else f" The light is tinted {color}."
    return (f"Relight this image. Change only the lighting: add a {strength}, {quality} light source coming from "
            f"{_light_direction(sent)}, casting {shadows}, with matching highlights and reflections on the subject and scene.{tint} "
            "Do not change the content, composition, colours of objects or the subject's appearance. " + KEEP)


def _angle(sent: dict) -> str:
    rot, tilt, zoom = (int(_num(sent.get("rotation"), -90, 90)), int(_num(sent.get("tilt"), -60, 60)),
                       int(_num(sent.get("zoom"), -10, 10)))
    steps = []
    if rot:
        steps.append(f"orbit the camera {abs(rot)} degrees around the subject to the {'right' if rot > 0 else 'left'}")
    if tilt:
        steps.append(f"{'raise' if tilt > 0 else 'lower'} the camera by {abs(tilt)} degrees "
                     f"({'looking down on' if tilt > 0 else 'looking up at'} the subject)")
    if zoom:
        steps.append(f"{'move the camera closer' if zoom > 0 else 'pull the camera back'} ({abs(zoom)} on a scale of 10)")
    if not steps:
        steps.append("keep the same camera position")
    return ("Re-photograph this exact scene from a different camera position: " + ", ".join(steps) + ". Render what "
            "that new viewpoint would really show, with correct perspective, and keep the subject, clothing, objects, "
            "lighting, colours and style the same. Return only the new image.")


def _text(sent: dict) -> tuple[str, str]:
    edits = sent.get("edits")
    if not isinstance(edits, list) or not 0 < len(edits) <= MAX_TEXT_EDITS:
        return "", "Change at least one line of text."
    lines = []
    for e in edits:
        a, b = (e or {}).get("from"), (e or {}).get("to")
        if not (isinstance(a, str) and isinstance(b, str) and a.strip() and len(a) <= 200 and len(b) <= 200):
            return "", "Change at least one line of text."
        lines.append(f'- "{a.strip()}" → "{b.strip()}"' if b.strip() else f'- "{a.strip()}" → remove this text')
    return ("Edit the text in this image. Make exactly these changes:\n" + "\n".join(lines) + "\nKeep each text's font, "
            "size, colour, effects, perspective and position, and keep every other part of the image unchanged. "
            "Return only the edited image."), ""


def _expand(sent: dict) -> str:
    extra = str(sent.get("prompt") or "").strip()[:300]
    return ("Outpaint this image. The flat bright magenta (#FF00FF) areas are empty canvas: replace all of them with a "
            "seamless, natural continuation of the picture (same scene, lighting, perspective, style and detail). "
            "Keep the existing picture exactly as it is, in the same place and at the same size, and leave no magenta. "
            + (f"What the new area should show: {extra}. " if extra else "") + "Return only the finished image.")


OPS = {"enhance": lambda s: ENHANCE[s["type"]] + " " + KEEP, "relight": _relight, "angle": _angle, "expand": _expand}


def ai_request(sent: dict):
    """The image request for one AI tool, or a message saying what to fix."""
    model, op, url = sent.get("model"), sent.get("op"), sent.get("image_url")
    if model not in portrait.PORTRAIT_MODELS:
        return "Pick one of the listed models."
    if not portrait.link_ok(url):
        return "Add a picture first."
    if op == "text":
        prompt, message = _text(sent)
        if message:
            return message
    elif op == "enhance":
        if sent.get("type") not in ENHANCE:
            return "Pick one of the listed options."
        prompt = OPS[op](sent)
    elif op in OPS:
        prompt = OPS[op](sent)
    else:
        return "Unknown tool."
    return {"model": model, "prompt": prompt, "n": 1, "input_references": [{"type": "image_url", "image_url": {"url": url}}],
            "provider": {"allow_fallbacks": False}, **portrait.swap_shape(model, sent.get("width"), sent.get("height"))}


def detect_request(url: str) -> dict:
    return {"model": TEXT_MODEL, "stream": False, "max_tokens": 1500, "temperature": 0,
            "messages": [{"role": "system", "content": DETECT_SYSTEM},
                         {"role": "user", "content": [{"type": "text", "text": "List the text in this picture."},
                                                      {"type": "image_url", "image_url": {"url": url}}]}]}


def parse_texts(raw: str) -> list[dict]:
    """The model's reply as a clean list of {text, box}; box is 0..1 fractions, or None when it gave none."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        rows = json.loads(m.group(0)).get("texts") if m else []
    except ValueError:
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        text = str((r or {}).get("text") or "").strip()
        if not text:
            continue
        box = (r or {}).get("box")
        try:
            l, t, rt, b = (min(1.0, max(0.0, float(v) / 1000)) for v in box)
            box = [l, t, rt, b] if rt > l and b > t else None
        except (TypeError, ValueError):
            box = None
        out.append({"text": text[:200], "box": box})
    return out[:MAX_TEXT_EDITS * 3]
