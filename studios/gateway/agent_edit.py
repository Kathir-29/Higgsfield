from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import tempfile
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urljoin

import httpx

log = logging.getLogger(__name__)

MAX_CLIPS = 20
MAX_CAPTIONS = 40
MAX_OUTPUT_SECS = 300.0
MAX_INPUT_BYTES = 200 * 1024 * 1024
MAX_TOTAL_INPUT_BYTES = 600 * 1024 * 1024
_FETCH_TIMEOUT = 120.0
_PASS_TIMEOUT = 600.0
_PROBE_TIMEOUT = 20.0
_FPS = 30
_RENDER_SLOTS = asyncio.Semaphore(2)

ASPECT_DIMS_720 = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (720, 720), "4:5": (720, 900),
                   "21:9": (1280, 548)}
_RES_SCALE = {"480p": 480 / 720, "720p": 1.0, "1080p": 1.5}
TRANSITIONS = {"none", "fade", "dissolve", "wipeleft", "wiperight", "slideleft", "slideright",
               "circleopen", "fadeblack", "zoomin"}
_LOGO_POS = {"top-left", "top-right", "bottom-left", "bottom-right", "center"}


class EditError(Exception):
    pass


async def fetch_to_path(url: str, dest: str, max_bytes: int = MAX_INPUT_BYTES) -> int:
    if re.match(r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?)?/files/", url):
        import library
        path = library.file_path(url)
        if not path:
            raise EditError("a source file is no longer in your library — add it again")
        if path.stat().st_size > max_bytes:
            raise EditError(f"a source file is larger than {max_bytes // (1024 * 1024)} MB")
        shutil.copyfile(path, dest)
        return path.stat().st_size
    from gateway.server._shared import _assert_public_http_url
    try:
        async with httpx.AsyncClient(follow_redirects=False) as client:
            for _ in range(4):
                _assert_public_http_url(url)
                async with client.stream("GET", url, timeout=_FETCH_TIMEOUT) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        url = urljoin(url, resp.headers["location"])
                        continue
                    resp.raise_for_status()
                    total = 0
                    with open(dest, "wb") as f:
                        async for chunk in resp.aiter_bytes():
                            total += len(chunk)
                            if total > max_bytes:
                                raise EditError(f"a source file is larger than {max_bytes // (1024 * 1024)} MB")
                            f.write(chunk)
                    return total
    except EditError:
        raise
    except Exception as e:
        raise EditError(f"could not download {url[:120]} ({type(e).__name__}) — use a direct, public "
                        "link to the file") from e
    raise EditError("too many redirects while downloading a source file")


Fetcher = Callable[[str, str], Awaitable[int]]


async def _run(args: list[str], timeout: float = _PASS_TIMEOUT) -> tuple[int, str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            *args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE)
    except FileNotFoundError:
        raise EditError("video editing isn't available on this server (ffmpeg missing)")
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise EditError("the render took too long — try fewer or shorter clips, or a lower resolution")
    except asyncio.CancelledError:
        proc.kill()
        raise
    text = (out or b"").decode("utf-8", "replace") if args[0] == "ffprobe" else (err or b"").decode("utf-8", "replace")
    return proc.returncode or 0, text


async def probe(path: str) -> dict:
    rc, out = await _run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
                          "-show_streams", path], timeout=_PROBE_TIMEOUT)
    try:
        data = json.loads(out)
    except ValueError:
        data = {}
    if rc != 0 or not data.get("streams"):
        raise EditError("a source file isn't a readable video/audio file")
    v = next((s for s in data["streams"] if s.get("codec_type") == "video"), None)
    a = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    dur = None
    for src in (data.get("format") or {}, v or {}, a or {}):
        try:
            dur = float(src.get("duration"))
            break
        except (TypeError, ValueError):
            continue
    if dur is None or dur <= 0:
        raise EditError("could not read a source file's duration")
    fps = None
    if v and v.get("avg_frame_rate") and "/" in v["avg_frame_rate"]:
        n, _, d = v["avg_frame_rate"].partition("/")
        try:
            fps = round(float(n) / float(d), 2) if float(d) else None
        except ValueError:
            fps = None
    return {"duration": round(dur, 3), "width": (v or {}).get("width"), "height": (v or {}).get("height"),
            "has_video": v is not None, "has_audio": a is not None, "fps": fps}


def _num(x: Any, default: Optional[float] = None, lo: Optional[float] = None,
         hi: Optional[float] = None) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return default
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def _atempo(speed: float) -> str:
    parts = []
    while speed > 2.0:
        parts.append("atempo=2.0")
        speed /= 2.0
    while speed < 0.5:
        parts.append("atempo=0.5")
        speed /= 0.5
    parts.append(f"atempo={speed:.4f}")
    return ",".join(parts)


_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]


def _font(size: int, text: str):
    from PIL import ImageFont
    wants_cjk = any(ord(c) > 0x2E80 for c in text)
    cands = _FONT_CANDIDATES if wants_cjk else _FONT_CANDIDATES[2:] + _FONT_CANDIDATES[:2]
    for p in cands:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def render_caption_png(text: str, width: int, height: int, position: str, size_px: int, path: str) -> None:
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = _font(size_px, text)
    max_w = int(width * 0.86)

    def wrap(t: str) -> list[str]:
        lines: list[str] = []
        for para in t.split("\n"):
            cur = ""
            tokens = re.findall(r"\S+\s*|\s+", para) if " " in para else list(para)
            for tok in tokens:
                trial = cur + tok
                if cur and d.textlength(trial.rstrip(), font=font) > max_w:
                    lines.append(cur.rstrip())
                    cur = tok.lstrip()
                else:
                    cur = trial
            lines.append(cur.rstrip())
        return [ln for ln in lines if ln] or [""]

    lines = wrap(text)
    line_h = int(size_px * 1.25)
    block_h = line_h * len(lines)
    block_w = max(int(d.textlength(ln, font=font)) for ln in lines)
    pad = int(size_px * 0.35)
    if position == "top":
        top = int(height * 0.08)
    elif position == "center":
        top = (height - block_h) // 2
    else:
        top = int(height * 0.90) - block_h
    left = (width - block_w) // 2
    d.rounded_rectangle([left - pad, top - pad // 2, left + block_w + pad, top + block_h + pad // 2],
                        radius=pad, fill=(0, 0, 0, 120))
    for i, ln in enumerate(lines):
        lw = d.textlength(ln, font=font)
        d.text(((width - lw) / 2, top + i * line_h), ln, font=font, fill=(255, 255, 255, 255),
               stroke_width=max(2, size_px // 14), stroke_fill=(0, 0, 0, 255))
    img.save(path)


def _validate(spec: dict) -> dict:
    clips = spec.get("clips")
    if not isinstance(clips, list) or not clips:
        raise EditError("clips is required — a list of {url, start?, end?, speed?, mute?}")
    if len(clips) > MAX_CLIPS:
        raise EditError(f"at most {MAX_CLIPS} clips per edit")
    for i, c in enumerate(clips):
        if not isinstance(c, dict) or not isinstance(c.get("url"), str) or not c["url"].startswith(("http", "/files/")):
            raise EditError(f"clips[{i}].url must be an http(s) link or one of your /files/ links to a video")
    tr = (spec.get("transition") or "none").lower()
    if tr not in TRANSITIONS:
        raise EditError(f"unknown transition '{tr}' — use one of: {', '.join(sorted(TRANSITIONS))}")
    ar = spec.get("aspect_ratio")
    if ar is not None and ar not in ASPECT_DIMS_720:
        raise EditError(f"unknown aspect_ratio '{ar}' — use one of: {', '.join(ASPECT_DIMS_720)}")
    res = spec.get("resolution") or "720p"
    if res not in _RES_SCALE:
        raise EditError("resolution must be 480p, 720p or 1080p")
    caps = spec.get("captions") or []
    if len(caps) > MAX_CAPTIONS:
        raise EditError(f"at most {MAX_CAPTIONS} captions per edit")
    return {"tr": tr, "ar": ar, "res": res}


def _out_dims(ar: str, res: str) -> tuple[int, int]:
    w, h = ASPECT_DIMS_720[ar]
    s = _RES_SCALE[res]
    return (int(w * s) // 2 * 2, int(h * s) // 2 * 2)


def _nearest_ar(w: Optional[int], h: Optional[int]) -> str:
    if not w or not h:
        return "16:9"
    r = w / h
    return min(("16:9", "9:16", "1:1", "4:5"), key=lambda k: abs(ASPECT_DIMS_720[k][0] / ASPECT_DIMS_720[k][1] - r))


async def _normalise_clip(src: str, info: dict, c: dict, dims: tuple[int, int], fit: str, out: str) -> float:
    w, h = dims
    start = _num(c.get("start"), 0.0, lo=0.0) or 0.0
    end = _num(c.get("end"), None)
    if start >= info["duration"]:
        raise EditError(f"clip start {start}s is past the clip's end ({info['duration']}s)")
    end = min(end, info["duration"]) if end else info["duration"]
    if end <= start + 0.05:
        raise EditError("a clip's end must be after its start")
    speed = _num(c.get("speed"), 1.0, lo=0.25, hi=4.0)
    out_dur = (end - start) / speed
    if fit == "crop":
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    else:
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    vf += f",setsar=1,fps={_FPS},setpts=PTS/{speed:.4f},format=yuv420p"
    args = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", src]
    use_audio = info["has_audio"] and not c.get("mute")
    fc = f"[0:v]{vf}[v]"
    if use_audio:
        fc += f";[0:a]{_atempo(speed)},aresample=44100,aformat=channel_layouts=stereo,apad,atrim=0:{out_dur:.3f}[a]"
    else:
        fc += f";anullsrc=r=44100:cl=stereo,atrim=0:{out_dur:.3f}[a]"
    args += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{out_dur:.3f}",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "160k",
             "-ar", "44100", "-threads", "2", out]
    rc, err = await _run(args)
    if rc != 0 or not os.path.isfile(out):
        log.warning("edit pass1 failed: %s", err[-600:])
        raise EditError("could not process one of the clips (unreadable or unsupported video)")
    return out_dur


async def _join(paths: list[str], durs: list[float], tr: str, td: float, out: str) -> float:
    n = len(paths)
    args = ["ffmpeg", "-hide_banner", "-nostdin", "-y"]
    for p in paths:
        args += ["-i", p]
    if tr == "none":
        refs = "".join(f"[{i}:v][{i}:a]" for i in range(n))
        fc = f"{refs}concat=n={n}:v=1:a=1[v][a]"
        total = sum(durs)
    else:
        td = min(td, 0.45 * min(durs))
        parts, acc, vlast, alast = [], durs[0], "[0:v]", "[0:a]"
        for i in range(1, n):
            vo, ao = ("[v]", "[a]") if i == n - 1 else (f"[v{i}]", f"[a{i}]")
            parts.append(f"{vlast}[{i}:v]xfade=transition={tr}:duration={td:.3f}:offset={acc - td:.3f}{vo}")
            parts.append(f"{alast}[{i}:a]acrossfade=d={td:.3f}{ao}")
            vlast, alast = vo, ao
            acc = acc - td + durs[i]
        total = acc
        fc = ";".join(parts)
    args += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "18", "-c:a", "aac", "-b:a", "160k", "-threads", "2", out]
    rc, err = await _run(args)
    if rc != 0 or not os.path.isfile(out):
        log.warning("edit join failed: %s", err[-600:])
        raise EditError("could not join the clips")
    return total


async def inspect_videos(urls: list[str], fetch: Fetcher = fetch_to_path) -> list[dict]:
    if not urls or len(urls) > MAX_CLIPS:
        raise EditError(f"give 1-{MAX_CLIPS} urls")
    tmp = tempfile.mkdtemp(prefix="agent-inspect-")
    try:
        out = []
        for i, u in enumerate(urls):
            p = os.path.join(tmp, f"{i}.bin")
            try:
                await fetch(u, p)
                out.append({"url": u, **await probe(p)})
            except EditError as e:
                out.append({"url": u, "error": str(e)})
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


async def render_edit(spec: dict, fetch: Fetcher = fetch_to_path) -> tuple[bytes, dict]:
    v = _validate(spec)
    async with _RENDER_SLOTS:
        tmp = tempfile.mkdtemp(prefix="agent-edit-")
        try:
            return await _render(spec, v, tmp, fetch)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


async def _get(url: str, path: str, fetch: Fetcher, budget: list[int]) -> None:
    budget[0] += await fetch(url, path)
    if budget[0] > MAX_TOTAL_INPUT_BYTES:
        raise EditError("the source files are too large in total — use fewer or shorter clips")


async def _render(spec: dict, v: dict, tmp: str, fetch: Fetcher) -> tuple[bytes, dict]:
    clips = spec["clips"]
    budget = [0]
    srcs = []
    for i, c in enumerate(clips):
        p = os.path.join(tmp, f"src{i}.bin")
        await _get(c["url"], p, fetch, budget)
        info = await probe(p)
        if not info["has_video"]:
            raise EditError(f"clips[{i}] has no video track")
        srcs.append((p, info))

    ar = v["ar"] or _nearest_ar(srcs[0][1]["width"], srcs[0][1]["height"])
    dims = _out_dims(ar, v["res"])
    fit = "crop" if spec.get("fit") == "crop" else "pad"

    norm, durs = [], []
    for i, (c, (p, info)) in enumerate(zip(clips, srcs)):
        o = os.path.join(tmp, f"n{i}.mp4")
        durs.append(await _normalise_clip(p, info, c, dims, fit, o))
        norm.append(o)
    if sum(durs) > MAX_OUTPUT_SECS + 30:
        raise EditError(f"the result would be over {int(MAX_OUTPUT_SECS)} seconds — trim the clips")

    td = _num(spec.get("transition_secs"), 0.5, lo=0.1, hi=2.0)
    if len(norm) == 1:
        joined, total = norm[0], durs[0]
    else:
        joined = os.path.join(tmp, "joined.mp4")
        total = await _join(norm, durs, v["tr"], td, joined)
    if total > MAX_OUTPUT_SECS:
        raise EditError(f"the result would be {total:.0f}s — the limit is {int(MAX_OUTPUT_SECS)}s; trim the clips")

    final = await _compose(spec, joined, total, dims, tmp, fetch, budget)
    with open(final, "rb") as f:
        data = f.read()
    return data, {"duration_secs": round(total, 2), "width": dims[0], "height": dims[1], "aspect_ratio": ar,
                  "clips": len(clips), "transition": v["tr"], "bytes": len(data)}


async def _compose(spec: dict, joined: str, total: float, dims: tuple[int, int], tmp: str,
                   fetch: Fetcher, budget: list[int]) -> str:
    w, h = dims
    caps = [c for c in (spec.get("captions") or []) if isinstance(c, dict) and str(c.get("text") or "").strip()]
    logo, music, vo = spec.get("logo"), spec.get("music"), spec.get("voiceover")
    keep_orig = spec.get("keep_original_audio", True) is not False
    orig_vol = _num(spec.get("original_volume"), 1.0, lo=0.0, hi=2.0)
    if not (caps or logo or music or vo or not keep_orig or orig_vol != 1.0):
        return joined

    args = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", joined]
    n_in, vparts, last = 1, [], "[0:v]"

    pos = spec.get("caption_position") if spec.get("caption_position") in ("top", "center", "bottom") else "bottom"
    size_px = int(_num(spec.get("caption_size"), max(28, h // 18), lo=16, hi=h // 6))
    for i, c in enumerate(caps):
        png = os.path.join(tmp, f"cap{i}.png")
        render_caption_png(str(c["text"])[:300], w, h, pos, size_px, png)
        a = _num(c.get("start"), 0.0, lo=0.0)
        b = _num(c.get("end"), total, lo=a + 0.1)
        args += ["-i", png]
        vparts.append(f"{last}[{n_in}:v]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[vc{i}]")
        last = f"[vc{i}]"
        n_in += 1

    if isinstance(logo, dict) and logo.get("url"):
        lp = os.path.join(tmp, "logo.bin")
        await _get(logo["url"], lp, fetch, budget)
        lpos = logo.get("position") if logo.get("position") in _LOGO_POS else "top-right"
        pct = _num(logo.get("width_pct"), 15.0, lo=4.0, hi=50.0)
        m = max(12, w // 50)
        xy = {"top-left": f"{m}:{m}", "top-right": f"W-w-{m}:{m}", "bottom-left": f"{m}:H-h-{m}",
              "bottom-right": f"W-w-{m}:H-h-{m}", "center": "(W-w)/2:(H-h)/2"}[lpos]
        a = _num(logo.get("start"), 0.0, lo=0.0)
        b = _num(logo.get("end"), total, lo=a + 0.1)
        args += ["-i", lp]
        vparts.append(f"[{n_in}:v]scale={int(w * pct / 100) // 2 * 2}:-2,format=rgba[lg]")
        vparts.append(f"{last}[lg]overlay={xy}:enable='between(t,{a:.2f},{b:.2f})'[vlogo]")
        last = "[vlogo]"
        n_in += 1

    aparts, mix = [], []
    if keep_orig:
        aparts.append(f"[0:a]volume={orig_vol:.2f}[ao]")
        mix.append("[ao]")
    music_label = None
    if isinstance(music, dict) and music.get("url"):
        mp = os.path.join(tmp, "music.bin")
        await _get(music["url"], mp, fetch, budget)
        args += ["-stream_loop", "-1", "-i", mp]
        mv = _num(music.get("volume"), 0.25, lo=0.0, hi=2.0)
        fo = _num(music.get("fade_out_secs"), 1.5, lo=0.0, hi=min(10.0, total))
        aparts.append(f"[{n_in}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,volume={mv:.2f},"
                      f"afade=t=out:st={max(0.0, total - fo):.3f}:d={fo:.2f}[am]")
        music_label = "[am]"
        n_in += 1
    vo_label = None
    if isinstance(vo, dict) and vo.get("url"):
        vp = os.path.join(tmp, "vo.bin")
        await _get(vo["url"], vp, fetch, budget)
        args += ["-i", vp]
        vv = _num(vo.get("volume"), 1.0, lo=0.0, hi=3.0)
        st_ms = int((_num(vo.get("start"), 0.0, lo=0.0) or 0.0) * 1000)
        aparts.append(f"[{n_in}:a]adelay={st_ms}|{st_ms},volume={vv:.2f}[avo]")
        vo_label = "[avo]"
        n_in += 1
    if music_label and vo_label and spec.get("duck_music", True) is not False:
        aparts.append("[avo]asplit=2[avo1][avo2]")
        aparts.append("[am][avo2]sidechaincompress=threshold=0.04:ratio=8:attack=20:release=400[amd]")
        music_label, vo_label = "[amd]", "[avo1]"
    if music_label:
        mix.append(music_label)
    if vo_label:
        mix.append(vo_label)

    fc_parts = list(vparts)
    maps = []
    if vparts:
        fc_parts.append(f"{last}format=yuv420p[vout]")
        maps += ["-map", "[vout]"]
    else:
        maps += ["-map", "0:v"]
    if mix:
        fc_parts += aparts
        if len(mix) == 1:
            fc_parts.append(f"{mix[0]}alimiter=limit=0.95[aout]")
        else:
            fc_parts.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.95[aout]")
        maps += ["-map", "[aout]"]
    else:
        maps += ["-an"]
    out = os.path.join(tmp, "final.mp4")
    args += ["-filter_complex", ";".join(fc_parts)] if fc_parts else []
    args += maps + ["-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
    if mix:
        args += ["-c:a", "aac", "-b:a", "160k"]
    args += ["-movflags", "+faststart", "-threads", "2", out]
    rc, err = await _run(args)
    if rc != 0 or not os.path.isfile(out):
        log.warning("edit compose failed: %s", err[-800:])
        raise EditError("could not apply captions/logo/audio — check the music, voice-over and logo links are "
                        "readable audio/image files")
    return out
