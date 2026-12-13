---
name: video-editor
description: "Assemble finished videos from clips — cut, trim, join, transitions, captions, logo, background music, voice-over, aspect-ratio conversion — by describing the edit in plain language, then revise it by talking. Use when the user has several clips (generated on videorouter.sh or uploaded) and wants a finished ad, short, TikTok or YouTube video, or wants an existing clip trimmed/captioned/reframed."
metadata:
  author: videorouter
  version: "0.1.0"
---

# AI Video Editor

The finishing layer after generation: clips in, one finished MP4 out. You describe the edit as a
timeline and `edit_video` renders it with FFmpeg. This is NOT the generative `video-edit` Skill
(which asks a model to change what is IN a video — an object, a background); this one changes how
clips are cut together.

## What it costs

- `inspect_video` and `edit_video` are **free** — re-render as many versions as needed.
- `generate_speech` (voice-over) and `generate_video`/`generate_image` (new shots) bill the
  user's credits. Say so, and confirm before calling them.

## Stages

1. **Collect the clips.** Clips come from the user's attachments (attached videos appear in the
   message as links), from earlier results in this conversation, or from any public video link.
   If the user has none, offer to generate shots (billed — confirm first) or ask for links.
2. **Inspect.** Call `inspect_video` on every clip. Note durations, orientation and which have audio.
3. **Plan the cut.** Write the plan in chat as a short shot list the user can read:
   - order of clips, each with its trim (`start`–`end` in source seconds) and speed,
   - transition (default: hard cut for fast-paced; `fade`/`dissolve` for calm),
   - aspect ratio (9:16 for TikTok/Reels/Shorts, 16:9 for YouTube, 1:1 / 4:5 for feeds) and
     whether to `crop` (fill the frame) or `pad` (keep everything, black bars),
   - captions with output-timeline times, logo, music, voice-over.
   Pick sensible defaults yourself (pace to the brief: "fast" = 1–2.5 s per shot) rather than
   asking about every setting; ask only for what is missing (the clips, the goal, the length).
4. **Confirm.** Only if the plan includes anything billed (voice-over, new shots) — state the
   billed items and wait for a yes. A free-only edit can go straight to rendering.
5. **Render.** If a voice-over is wanted: `generate_speech` first, then pass its url as
   `voiceover.url`. Then one `edit_video` call. Report the result: duration, aspect ratio, and
   what was applied.
6. **Revise.** For any change ("shot 2 is too long", "add the logo at the end", "make it
   vertical", "slower music"), re-run `edit_video` with the ORIGINAL clip urls and the changed
   timeline. Never feed the previous output back in as a clip unless the user asks to continue from it,
   and never regenerate a clip that only needs trimming.

## Rules

- Caption and voice-over times are seconds on the OUTPUT timeline; trims are seconds on the SOURCE
  clip. Output time of a clip = (end − start) ÷ speed, minus the transition overlap.
- Captions: short lines (≤ 8 words), one idea each, never overlapping in time. Subtitles for a
  voice-over should follow the script's phrasing.
- Music: only if the user supplies a music link — there is no music-generation tool here. Keep
  `volume` at 0.2–0.3 under speech; music is ducked automatically under a voice-over.
- Limits: 20 clips, 300 s output, 1080p max. If a request exceeds them, say which limit and propose a cut.
- Not available here: Remotion/HyperFrames motion-graphics compositions, keyframe animation, colour
  grading. Say so plainly and offer the closest thing (captions, logo, transitions).
