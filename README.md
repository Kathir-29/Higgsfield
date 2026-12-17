<div align="center">

# Open Higgsfield: Unrestricted Open-Source Alternative to Higgsfield

</div>

> **The free, open-source alternative to Higgsfield.** Make images, videos, audio and finished clips with more than 240
> image and video models and four production studios, from one app: no content filters of its own, no closed ecosystem,
> no subscription. You pay your model provider only for what you generate. What a model will make is up to the model and
> the host that runs it: some filter, and the app does not add to that.

<p align="center"><img src="docs/free-open-source.jpg" width="720" alt="Free and open source. Uncensored."></p>

<div align="center">

[![Stars](https://img.shields.io/github/stars/synvia-corp/Open-Higgsfield?style=flat&logo=github&color=6d5df6)](https://github.com/synvia-corp/Open-Higgsfield/stargazers)
[![Release](https://img.shields.io/github/v/release/synvia-corp/Open-Higgsfield?color=6d5df6)](https://github.com/synvia-corp/Open-Higgsfield/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-6d5df6)](LICENSE)
[![Discord](https://img.shields.io/badge/Discord-join-6d5df6?logo=discord&logoColor=white)](https://discord.gg/wQ69enqVuq)

**[Try it online](https://videorouter.sh/open-higgsfield/)** &nbsp;·&nbsp; **[Download](#download-the-desktop-app)** &nbsp;·&nbsp; **[Docker](#run-it-with-docker)** &nbsp;·&nbsp; **[Docs](https://videorouter.sh/open-higgsfield/docs)** &nbsp;·&nbsp; **[CLI &amp; MCP](#command-line-and-mcp-for-developers-and-ai-assistants)**

<a href="https://www.youtube.com/watch?v=N2uzu5WOcKc"><img src="https://img.youtube.com/vi/N2uzu5WOcKc/maxresdefault.jpg" width="760" alt="Watch the Open Higgsfield video on YouTube"></a>

<sub>Click to watch the video on YouTube.</sub>

</div>

## Get started in a minute

| | | |
|---|---|---|
| **In your browser** | Nothing to install. Paste your API key and go. | [videorouter.sh/open-higgsfield](https://videorouter.sh/open-higgsfield/) |
| **Desktop app** | Mac (Apple silicon), Windows, Linux. No Python, no terminal. | [Download](#download-the-desktop-app) |
| **One line** (macOS, Linux) | Installs into `~/Open-Higgsfield` with its own Python environment. | `curl -fsSL https://raw.githubusercontent.com/synvia-corp/Open-Higgsfield/main/install.sh \| sh` |
| **Docker** | One command, your library in `./data`. | `docker compose up -d` ([details](#run-it-with-docker)) |

Then open http://localhost:8787, paste a [VideoRouter](https://videorouter.sh/api-keys), [OpenRouter](https://openrouter.ai/keys), Vercel or [ImagineArt](https://platform.imagine.art) key in Settings, and make something. No key? [Run a model on your own GPU](#run-models-on-your-own-gpu) instead.

## Supported models, APIs and local inference

| | What is supported |
|---|---|
| **Image** | Text to image and edit with reference pictures (GPT Image, FLUX.3, Seedream 5.5, Nano Banana, Qwen-Image, Ideogram and more), upscale |
| **Video** | Text, image (start and end frame) and reference to video (Seedance 2.5, Kling 4.0, Veo 3.1, Wan 2.5, MiniMax H3, Hailuo, Vidu, PixVerse and more); edit, extend, upscale, motion control, remix, lip sync, face swap |
| **Audio** | Text to speech (82 voices), voice cloning, voice changer (a recording or live), music |
| **Apps** | AI Agent, Ads, Marketing, Shorts and Faceless studios, Workflows, AI Clipping, AI Influencer, Vibe Motion |
| **Cloud APIs (your own key)** | [VideoRouter](https://videorouter.sh/api-keys) (everything), [OpenRouter](https://openrouter.ai/keys) (pictures, video, AI Clipping), [Vercel AI Gateway](https://vercel.com/docs/ai-gateway/authentication-and-byok) (pictures, video), [ImagineArt](https://platform.imagine.art) (pictures, video). The [provider table](#pick-your-api-provider) lists what each one covers |
| **On your own GPU (no key)** | 19 models: Z-Image, SDXL, Stable Diffusion 1.5, FLUX, Qwen-Image (pictures); MiniMax H3, Wan 2.1 and 2.2, LTX, HunyuanVideo (video), through [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) or [Wan2GP](https://github.com/deepbeepmeep/Wan2GP). One-click engine on a Mac with Apple silicon and on Windows; build it yourself on Linux. [Details](#run-models-on-your-own-gpu) |
| **For developers** | A [CLI and an MCP server](#command-line-and-mcp-for-developers-and-ai-assistants) (Claude Code, Cursor, Codex), an HTTP API, and a code base where a new provider or local model is a few lines |

## Screenshots

**Image**: create pictures with GPT Image, FLUX, Seedream and more

<img src="docs/showcase-image.jpg" alt="Image">

**Video**: start and end frame, references, edit, extend and motion control, with everything you made kept in History

<img src="docs/screenshots/video.jpg" alt="Video">

**Edit Video**: change a clip by describing the change

<img src="docs/screenshots/edit-video.jpg" alt="Edit Video">

**Marketing Studio**: turn any product into ready-to-post content

<img src="docs/screenshots/marketing-studio.jpg" alt="Marketing Studio">

**Shorts Studio**: short videos from presets. Ads and Faceless studios sit next to it

<img src="docs/screenshots/shorts-studio.jpg" alt="Shorts Studio">

An independent project: Open Higgsfield is not affiliated with, endorsed by or connected to Higgsfield. What a model will make is up to the model and the host that runs it: some filter, and the app does not add to that.

## Try it online: no install

**Hosted version: [https://videorouter.sh/open-higgsfield/](https://videorouter.sh/open-higgsfield/)**

The whole app (Image, Video, Audio, AI Agent and the studios) in your browser. There is nothing to install and no
account to create: paste your own [VideoRouter API key](https://videorouter.sh/api-keys) when it asks for one, and
generations are billed to it. Your library is kept apart from everyone else's and is found again by the same key (see
[Hosted version](#hosted-version)). Models that run on your own GPU need the app on your own computer.

Developer docs: [videorouter.sh/open-higgsfield/docs](https://videorouter.sh/open-higgsfield/docs).

## Download the desktop app

One-click installers: no Python and no terminal required. The same app in its own window.

| Platform | Download |
|---|---|
| macOS, Apple silicon (M1 and later) | [Open-Higgsfield-mac-apple-silicon.dmg](https://github.com/synvia-corp/Open-Higgsfield/releases/latest/download/Open-Higgsfield-mac-apple-silicon.dmg) |
| Windows (x64) | [Open-Higgsfield-windows-setup.exe](https://github.com/synvia-corp/Open-Higgsfield/releases/latest/download/Open-Higgsfield-windows-setup.exe) |
| Linux (x64) | [Open-Higgsfield-linux.tar.gz](https://github.com/synvia-corp/Open-Higgsfield/releases/latest/download/Open-Higgsfield-linux.tar.gz), or build it yourself with `./packaging/build.sh` |

All releases: [github.com/synvia-corp/Open-Higgsfield/releases](https://github.com/synvia-corp/Open-Higgsfield/releases)

Your library, models and the local engine are kept in your user folder (`~/Library/Application Support/Open Higgsfield`
on a Mac, `%APPDATA%\Open Higgsfield` on Windows, `~/.local/share/Open Higgsfield` on Linux), so you can delete or
uninstall the app and keep your creations.

### macOS

The app is signed with a Developer ID certificate and notarized by Apple, so it opens like any other Mac app.

1. Open the `.dmg` and drag **Open Higgsfield** onto **Applications**.
2. Open it from Applications.

Intel Macs are not supported: run the app from source (see [Quick start](#quick-start)).

### Windows

Run `Open-Higgsfield-windows-setup.exe`. It installs for your user only (no administrator needed), adds a Start menu
entry and an uninstaller in Settings, Apps. The installer is not code-signed, so SmartScreen may warn you: choose
**More info**, then **Run anyway**.

### Linux

Unpack the file and run `Open Higgsfield/Open Higgsfield`. The Linux app has no window toolkit built in: it opens in
your browser and keeps running until you stop it (Ctrl+C in the terminal).

### Good to know

- Faceless Studio and pet lip-sync songs still need [ffmpeg](https://ffmpeg.org) installed on your computer.
- Models on your own GPU use the one-click engine install (see [Run models on your own GPU](#run-models-on-your-own-gpu));
  the Python package route is not in the desktop app.
- To build it yourself: `pip install -r requirements.txt pyinstaller pywebview`, then `./packaging/build.sh`; the app is
  in `dist/`.

## Quick start

Requires Python 3.9 or newer. Faceless Studio and pet lip-sync songs also need [ffmpeg](https://ffmpeg.org) on your PATH
(`brew install ffmpeg`, or your system's package).

```bash
git clone https://github.com/synvia-corp/Open-Higgsfield.git
cd Open-Higgsfield
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:8787 and look around. There is no sign-in. The first time you generate with a cloud model, the app opens
**Settings** for your API key ([VideoRouter](https://videorouter.sh/api-keys), [OpenRouter](https://openrouter.ai/keys), Vercel AI Gateway or [ImagineArt](https://platform.imagine.art)); generations are billed to it.

### Run it with Docker

```bash
git clone https://github.com/synvia-corp/Open-Higgsfield.git
cd Open-Higgsfield
docker compose up -d
```

Open http://localhost:8787. Your library is kept in `./data`, so removing the container keeps your work. The app has no
sign-in, so the compose file publishes it on this computer only (`127.0.0.1`); do not expose the port to a network you
do not trust. Update with `git pull && docker compose up -d --build`. Once a version is released, the image is also
published as `ghcr.io/synvia-corp/open-higgsfield` (`docker run -p 127.0.0.1:8787:8787 -v "$PWD/data:/data" ghcr.io/synvia-corp/open-higgsfield`).
Models on your own GPU need the app on your computer, not in a container.

For a copy that many people share, see [Hosted version](#hosted-version).

### Languages

The interface is in English and also in 简体中文, 日本語, 한국어, Español, Português, Français, Deutsch and Русский. Pick one from the
menu (the round button at the bottom left); it is remembered in your browser. Model names, prices and the text of your own
prompts are not translated. Text with no translation yet stays in English.

To add a language: add it to `NAMES` in `web/js/i18n.js`, put the English-to-translated table in `web/js/i18n-<code>.js` (copy
any other one), and translate its entries. `python scripts/i18n_strings.py` lists the English text the app shows, and
`python scripts/i18n_build.py <code> <folder>` turns translated chunks into that file.

### Pick your API provider

You do not have to use VideoRouter. In **Settings**, choose where your key is from; each key is kept in your browser and
sent only to that provider.

| Provider | Pictures | Video | AI Clipping | Voices, music, lip sync, face swap |
|---|---|---|---|---|
| [VideoRouter](https://videorouter.sh/api-keys) | yes | yes | yes | yes |
| [OpenRouter](https://openrouter.ai/keys) | yes, with reference pictures | yes: text, first frame, references | yes | no |
| [Vercel AI Gateway](https://vercel.com/docs/ai-gateway/authentication-and-byok) | yes (edits with the 5 models Vercel lists for it) | yes: text, first and last frame, references (37 models, Seedance, Veo, Kling, Wan...). Vercel needs $10 of gateway credit for video, and some models take pictures only as web links | no | no |
| [ImagineArt](https://platform.imagine.art) | yes, with reference pictures on the edit models | yes: text, first frame, references (ImagineArt, Kling, Seedance, MiniMax models) | no | no |

The model lists for OpenRouter, Vercel and ImagineArt are read from their public model endpoints (cached for six hours), so new models
appear without an update. Prices show where the provider gives a plain per-picture or per-second price; otherwise
the real cost is whatever your provider bills. Vercel support is written from Vercel's documentation and its open-source SDK (video has no REST page) and has not been
run with a real key yet.

## What you can do

- **Video:** text, image and reference to video; edit, extend, upscale; motion control; remix (put the person or
  object from your photos into a clip); lip sync (a photo that talks or sings, for people and pets; or dub a video you already have with new
  speech, keeping the footage); face swap
  (only with faces you have the right to use)
- **Image:** text to image, edit with reference images, upscale
- **Camera:** on the Image and Video pages, pick a camera, lens, focal length and aperture. The choice is added to the
  prompt that is sent; what you typed stays as it is. It only steers models that follow camera words in a prompt.
- **Audio:** text to speech, voice cloning, voice changer (a recording, or your microphone live), music
- **AI Agent:** describe what you want; it plans, asks you to confirm, then generates. Pick a Skill for a guided flow
- **Studios:** Ads (product and presenter ads), Marketing (ready-to-post content), Shorts (short videos from presets),
  Faceless (narrated, illustrated channel videos)
- **Workflows:** save a chain of steps and run it again: make a picture, change it, turn it into a video. Each step
  can start from the result of an earlier one. Write `{{idea}}` in a prompt and type the value when you run it.
  Steps run one after another in your browser (close the tab and it stops); each one is billed like the same
  generation on the Image or Video page, and you confirm before it starts. Results also land in Assets.
- **AI Clipping:** add a long video with someone talking in it; it listens, picks the best moments, and cuts them into
  short clips (optionally cropped to vertical 9:16). You can change titles and times before cutting. Listening and
  picking are billed to your API key (speech to text is a fraction of a cent a minute); cutting needs
  [ffmpeg](https://ffmpeg.org) on your computer (already in the hosted version), and videos up to 200 MB and 2 hours.
- **AI Influencer:** on the Image page. Pick a look from pictures (type, gender, age, skin, build, face, eyes, hair,
  style and more, 19 groups), or start from a photo of your own, and get one character sheet: front, three-quarter,
  side and a close-up of the same person. Save it and use it with "@" in any prompt. It runs on VideoRouter, on the
  model makers' own image models, and each sheet is billed to your API key like the same picture on the Image page.
- **Face Swap (photo):** on the Image page. Put the face from one photo onto another; you confirm you have permission
  to use the face. Also runs on VideoRouter. (Swapping a face in a video is under Video.)
- **Vibe Motion:** describe an animated graphic (kinetic typography, a chart, a logo reveal, a title card) and a chat model
  writes it as a small canvas animation. It plays at once in a sandboxed frame (no network, no access to the page);
  ask for changes with Remix, then **Make the video**: your browser draws it frame by frame (1280x720 at 30 fps for 16:9)
  and [ffmpeg](https://ffmpeg.org) makes the MP4. Only the writing is billed to your API key (about a cent); the result
  has no sound. Needs a provider with a chat model (VideoRouter or OpenRouter).
- **Explore Apps:** ten ready-made workflows (product photo to ad, logo reveal, storyboard, album cover that moves, and
  more). Pick one, fill in a few words, and run it in Workflows; change any step first if you like.
- **Assets:** every picture and video, searchable; **My Drive** for your own files and folders; your cloned **Voices**

## What is in the box

Counts are from the model catalog that ships with the app (one entry per model; several hosts can serve the same model).

| Category | Models | Examples |
|---|---|---|
| Text to image | 150 | gpt-image-1, FLUX.3 Image, Seedream 5.5, Nano Banana 2.1, Qwen-Image 2.0, Ideogram 4.6 |
| Image to image (edit with reference pictures) | 103 | the same families, with the models that take reference pictures |
| Text to video | 90 | Seedance 2.5, Kling 4.0, Veo 3.1, Wan 2.5, MiniMax H3, Hailuo 2.3, Vidu Q3, PixVerse V6 |
| Image to video (start and end frame) | 75 | the same families |
| Reference to video (people and objects from your photos, videos and audio) | 34 | the models that accept references |
| Audio | 82 voices, 2 music, 4 voice-changer and 2 voice-clone models | text to speech, music, voice changer, cloning |
| On your own computer | 12 | Z-Image, Stable Diffusion 1.5 and SDXL, MiniMax H3, Wan 2.2, LTX (see below) |

## How is it different from a hosted AI video platform?

| | A hosted platform | Open Higgsfield |
|---|---|---|
| Cost | Usually a subscription | The app is free. You pay your model provider for what you generate |
| Content filters | Set by the platform | None of its own. A model's host may filter |
| Models | The ones the platform offers | 240+ image and video models from many creators, and models on your own GPU |
| Where your work lives | On the platform | On your computer (`./data` or your user folder); the hosted version keeps a library per API key |
| Running it | Their website | Desktop app, `python app.py`, Docker, or the [hosted version](#try-it-online-no-install) |
| Changing it | No | The code is MIT licensed: add a provider or a local model in a few lines |

## Run models on your own GPU

19 image and video models can run on your own hardware. 12 run in Open Higgsfield itself:

| Model | Makes | Download | Memory | License |
|---|---|---|---|---|
| [`z-image-turbo`](#image-z-image-turbo-on-your-own-computer) | Pictures | 6.7 GB | 4.6 GB graphics at peak (1024x1024) | Apache-2.0 |
| [`z-image`](#image-stable-diffusion-15-sdxl-and-z-image) | Pictures | 6.7 GB | 12 GB | Apache-2.0 |
| [`sdxl-base-1.0`](#image-stable-diffusion-15-sdxl-and-z-image) | Pictures | 6.9 GB | 10 GB | CreativeML OpenRAIL++-M |
| [`dreamshaper-8`](#image-stable-diffusion-15-sdxl-and-z-image) | Pictures | 2.1 GB | 4 GB | None stated |
| [`realistic-vision-v5.1`](#image-stable-diffusion-15-sdxl-and-z-image) | Pictures | 2.1 GB | 4 GB | CreativeML OpenRAIL-M |
| [`anything-v5`](#image-stable-diffusion-15-sdxl-and-z-image) | Pictures | 2.1 GB | 4 GB | CreativeML OpenRAIL-M |
| [`minimax/h3`](#video-minimax-h3) | Video with sound | 35.5 GB | 24 GB graphics | [MiniMax H3 Community License](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE), **with excluded countries** |
| [`ltx-2.5`](#video-wan-22-and-ltx) | Video with sound | 41.7 GB | 24 GB graphics + 48 GB main | LTX-2.x Community License and Gemma terms |
| [`ltx-2.3`](#video-wan-22-and-ltx) | Video with sound | 28.1 GB | 24 GB graphics + 32 GB main | LTX-2.x Community License and Gemma terms |
| [`wan-2.2-a14b`](#video-wan-22-and-ltx) | Text to video | 25.6 GB | 16 GB graphics + 32 GB main | Apache-2.0 |
| [`Wan2.2-I2V-A14B`](#video-wan-22-and-ltx) | Image to video | 25.6 GB | 16 GB graphics + 32 GB main | Apache-2.0 |
| [`wan-2.2-ti2v-5b`](#video-wan-22-and-ltx) | Text and image to video | 12.9 GB | 12 GB graphics + 16 GB main | Apache-2.0 |

7 more run through [Wan2GP](#video-and-pictures-with-wan2gp-nvidia-or-amd-graphics-card), which you install yourself (NVIDIA or AMD card):

- **Pictures:** `flux-dev`, `qwen-image`
- **Video:** `wan-2.1-1.3b`, `wan-2.2-t2v`, `wan-2.2-i2v`, `hunyuan-video-1.5`, `ltx-2-distilled`

The engine itself supports [many more model families](#every-model-stable-diffusioncpp-supports), and
[adding one](#adding-a-local-model) is a row in a table.

**What we have run:** `z-image-turbo` (RTX A4000 16 GB, and a Mac with an M-series chip), `minimax/h3` (NVIDIA L4
24 GB) and `dreamshaper-8` (Apple silicon Mac). The other models are not tested on a real GPU yet, and their memory
figures are estimates.

Running a model yourself needs no API key.

### One-click engine (Mac with Apple silicon, Windows)

Models run on [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp). On a Mac with Apple silicon and
on Windows you do not have to build it: start the app, pick a model that can run on your computer (type `local` in the
model list), choose the host **This computer** and press **Install engine**. The app downloads the release this app was
tested with (48 MB on a Mac, 32 MB on Windows with Vulkan, about 1 GB on Windows with an NVIDIA card), checks its
SHA-256 and puts it in `./engine-prebuilt`. Then press **Download** for the model. Making videos also needs
[ffmpeg](https://ffmpeg.org) (`brew install ffmpeg`, or `winget install ffmpeg`).

On Linux there is no ready-made NVIDIA build: follow the steps below to compile the engine.

What we tested: on a Mac with an M-series chip and 17 GB of memory, the one-click install and a Z-Image Turbo picture
(1024x1024, 8 steps) took about 5.5 minutes, loading the model included. Windows and the video models through the
one-click engine are not tested yet.

### Image: Z-Image Turbo on your own computer

You need Python 3.9 or newer and a C++ compiler (on a Mac, `xcode-select --install`; on Linux, `g++`).

1. Follow the [Quick start](#quick-start) up to `pip install -r requirements.txt`.
2. Install the engine, unless you use the one-click install above. It is compiled on your machine, which takes about
   10 minutes:

   ```bash
   CMAKE_ARGS="-DSD_METAL=ON" pip install -r requirements-local.txt   # Mac with Apple silicon
   CMAKE_ARGS="-DSD_CUDA=ON" pip install -r requirements-local.txt    # NVIDIA, with the CUDA toolkit installed
   ```

3. Start the app with `python app.py` and open http://localhost:8787.
4. On the Image page, open the model list and pick **z-image-turbo** (type `local` to find models that can run on your
   computer). **This computer** is one of its hosts, next to the cloud ones, and is chosen first once the engine is
   installed. Press **Download** (once). The files go to `./models`; set `MODELS_DIR` to keep them elsewhere. An
   interrupted download continues where it stopped. To use a cloud host instead, pick it in the same list.

   ![Choosing a host for z-image-turbo: this computer or a cloud provider](docs/local-model-hosts.jpg)

5. Write a prompt and generate.

### Image: Z-Image Turbo on a rented RunPod GPU

1. Add your SSH public key in your [RunPod](https://www.runpod.io) account settings.
2. Create a pod:
   - GPU: RTX A4000 16 GB (US$0.25 per hour on Secure Cloud in December 2026)
   - Image: `runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04` (it has the CUDA compiler)
   - Container disk: 40 GB
   - Expose TCP port 22. Do **not** expose port 8787
3. Connect with the "SSH over exposed TCP" command from the pod page, adding a tunnel for the app:

   ```bash
   ssh -L 8787:127.0.0.1:8787 root@<pod-ip> -p <ssh-port> -i ~/.ssh/id_ed25519
   ```

4. On the pod:

   ```bash
   git clone https://github.com/synvia-corp/Open-Higgsfield.git
   cd Open-Higgsfield
   python3 -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   export PATH=/usr/local/cuda/bin:$PATH      # without this the build cannot find the CUDA compiler
   nvcc --version                             # must print a version
   CMAKE_ARGS="-DSD_CUDA=ON" pip install -r requirements-local.txt
   python app.py
   ```

5. Open http://localhost:8787 **on your own computer**, then download the model and generate as above.
6. When you are done, copy your results and **terminate** the pod. It is billed while it exists, and terminating
   deletes everything on it:

   ```bash
   scp -r -P <ssh-port> root@<pod-ip>:Open-Higgsfield/data ./runpod-results   # run on your own computer
   ```

What we measured on that pod: engine build 8.5 minutes, model download 70 seconds, one picture about 30 seconds
(including loading the model), peak graphics memory 4.6 GB for one 1024x1024 picture.

Good to know:

- Text to image only. No reference pictures, editing or upscaling.
- The studios and the AI Agent do not use local models.
- Lettering inside a picture can be misspelled.
- One request is generated at a time, and the model is loaded again for each request.
- Not tested yet: Windows, AMD, and cards with 8 GB or less.

### Image: Stable Diffusion 1.5, SDXL and Z-Image

These run in the app itself, like Z-Image Turbo: install the optional package once (`pip install -r requirements-local.txt`),
then on the Image page pick the model, the host **This computer**, and press **Download** (once). Text to image only.

| Model | Good for | Download | Memory | License |
|---|---|---|---|---|
| `dreamshaper-8` | All round: portraits, landscapes, art (SD 1.5, 512 px) | 2.1 GB | 4 GB | No license is stated on its [Hugging Face page](https://huggingface.co/Lykon/DreamShaper); check its [Civitai page](https://civitai.com/models/4384/dreamshaper) |
| `realistic-vision-v5.1` | Photorealistic people (SD 1.5, 512 px) | 2.1 GB | 4 GB | [CreativeML OpenRAIL-M](https://huggingface.co/spaces/CompVis/stable-diffusion-license) |
| `anything-v5` | Anime and illustration (SD 1.5, 512 px) | 2.1 GB | 4 GB | CreativeML OpenRAIL-M |
| `sdxl-base-1.0` | Higher resolution (about 1 megapixel) | 6.9 GB | 10 GB | [CreativeML OpenRAIL++-M](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md) |
| `z-image` | Z-Image at full quality, 28 steps (Turbo takes 8) | 3.9 GB, plus the 2.8 GB of text encoder and VAE it shares with Turbo | 12 GB | Apache-2.0 |

**What we ran.** `dreamshaper-8` on an Apple Silicon Mac: the download matched its checksum and a 768x448 picture took
67 seconds, loading included. The other four were added with the same code and have not been run: the memory figures
are estimates from file sizes, and the steps and settings are untested defaults. Tell us what you see in an issue.

SD 1.5 models make 512 pixel pictures (the sizes follow the aspect ratio you pick), so for larger pictures use SDXL or
Z-Image. The Stable Diffusion models come with a built-in negative prompt against bad hands and low quality.

### Video: MiniMax H3

**Read the license first.** The [MiniMax H3 Community License](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE)
is not an open-source license. As published on 2 August 2026:

- It **excludes the United States, the European Union, the United Kingdom and the Republic of Korea**. It does not
  permit using the model **or its outputs** there; MiniMax asks people in those places to contact them for a license.
- Products with more than US$20 million in yearly revenue need written authorization.
- Commercial products must prominently display "MiniMax H3".
- Outputs may not be used to improve other AI models.

Check the current text yourself. If it does not cover you, do not follow these steps; pick a cloud host for
**minimax/h3** instead.

You need an NVIDIA card with 24 GB (what we tested), at least 64 GB of disk, git, cmake, a C++ compiler, the CUDA
toolkit and ffmpeg.

1. Follow the [Quick start](#quick-start) up to `pip install -r requirements.txt`.
2. Build the video engine ([stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp)) into `./engine`.
   With CUDA this took 20 to 30 minutes on a rented machine with 13 CPU cores:

   ```bash
   sh scripts/build_video_engine.sh
   ```

   To use an `sd-cli` you already have, set `SD_CLI` to its path instead.
3. Start the app with `python app.py` and open http://localhost:8787.
4. On the Video page, open the model list, type `local`, pick **minimax/h3** and then the host **This computer**.
   Press **Download** (once, 35.5 GB).
5. Write a prompt and generate. For image to video, add a start frame (and, if you like, an end frame).

**On a rented RunPod GPU**, follow the [steps for images](#image-z-image-turbo-on-a-rented-runpod-gpu) with these
changes: a 24 GB card, image `runpod/pytorch:2.8.0-py3.11-cuda12.8.1-cudnn-devel-ubuntu22.04`, 100 GB of container
disk, and instead of installing `requirements-local.txt`:

```bash
apt-get update && apt-get install -y ffmpeg
pip install cmake
sh scripts/build_video_engine.sh
```

What we measured (December 2026, NVIDIA L4 24 GB, 864x480, 20 steps):

| Video | Time, including loading the model |
|---|---|
| 2 seconds (56 frames), text to video | about 4 minutes |
| 5 seconds (124 frames), text to video, from the app | about 9.5 minutes |

Graphics memory peaked at about 13 GB for the 2-second video; we saw 15 GB during the 5-second one.

Good to know:

- Sizes are about 480p, in 16:9, 9:16, 1:1, 4:3 or 3:4. Lengths are about 2 or 5 seconds, always with sound.
- Text to video, and first and last frame. No reference pictures, videos or audio.
- One generation runs at a time, and the model is loaded again for each one. Videos wait their turn.
- If you close or restart the app, a video still being made is lost.
- Not tested yet: Mac, Windows, AMD, cards with less than 24 GB, and last-frame guidance.

### Video: Wan 2.2 and LTX

These use the same video engine as MiniMax H3: build it as in the [H3 steps](#video-minimax-h3) (steps 1 to 3), then on the
Video page pick the model and the host **This computer**, and press **Download** (once). Weights are 4-bit GGUF files
from Hugging Face. Text encoders and VAEs that several models use are kept once in `models/shared`.

| Model | Modes | Download | Memory (graphics + main) | License |
|---|---|---|---|---|
| `wan-2.2-ti2v-5b` | Text to video, image to video; 2 or 5 seconds at 24 fps; no sound | 12.9 GB | 12 GB or more + 16 GB | Apache-2.0 |
| `wan-2.2-a14b` | Text to video; 2 or 5 seconds at 16 fps; no sound | 25.6 GB | 16 GB or more + 32 GB | Apache-2.0 |
| `Wan2.2-I2V-A14B` | Image to video (start frame required); 2 or 5 seconds at 16 fps; no sound | 25.6 GB | 16 GB or more + 32 GB | Apache-2.0 |
| `ltx-2.3` | Text to video, image to video, first and last frame; 2 or 5 seconds at 24 fps; with sound | 28.1 GB | 24 GB or more + 32 GB | [LTX-2.x Community License](https://huggingface.co/unsloth/LTX-2.5-GGUF/blob/main/LICENSE) and Gemma terms |
| `ltx-2.5` | Text to video, image to video; 2 or 5 seconds at 24 fps; with sound | 41.7 GB | 24 GB or more + 48 GB | LTX-2.x Community License and Gemma terms |

**Not tested yet.** These were added from the stable-diffusion.cpp documentation and have not been run on a GPU in
this app: the memory figures are estimates from file sizes, and sizes (about 480p) and step counts are untested
defaults. Tell us what you see in an issue.

The LTX license is not an open-source license: companies with US$10 million or more in yearly revenue need a paid
licence from Lightricks for commercial use. Read it before you use the videos.

### Video and pictures with Wan2GP (NVIDIA or AMD graphics card)

[Wan2GP](https://github.com/deepbeepmeep/Wan2GP) runs Wan 2.1/2.2, Hunyuan Video 1.5, LTX-2, Flux and Qwen-Image on a
consumer graphics card. Install it yourself (`git clone` it and run its install script), then on the Video or Image page pick
a model whose host is **Wan2GP** and enter, in the box under the prompt, either

- **the Wan2GP folder** on this computer: each run is `python wgp.py --process`, or
- **the address of its MCP server** on another computer (a gaming PC, a rented RunPod), which you start there with
  `python wgp.py --mcp --mcp-api-version 1 --mcp-transport streamable-http --mcp-host 0.0.0.0 --mcp-port 7866` and reach as
  `http://<that computer>:7866/mcp`. Use `0.0.0.0` only on a network you trust.

Save checks that Wan2GP answers. Wan2GP downloads a model's weights itself the first time you use it. Wan2GP's own runtime needs
CUDA or ROCm, so on a Mac use the address option. Models: `wan-2.1-1.3b`, `wan-2.2-t2v`, `wan-2.2-i2v` (start frame required),
`hunyuan-video-1.5`, `ltx-2-distilled`, `flux-dev`, `qwen-image`; the clip length is the model's own default (about 5 seconds).
Desktop app only; the hosted version never runs local models.

**Not tested on a real GPU yet.** Written from Wan2GP's documentation and tested against stand-ins for `wgp.py` and its MCP server.

### Every model stable-diffusion.cpp supports

Open Higgsfield runs local models on [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp), which
supports all of the models below (as of December 2026; see its [model guides](https://github.com/leejet/stable-diffusion.cpp/tree/master/docs/models)
for the current list). **Engine only** means the engine can run the model but this app has no entry for it yet, so you
cannot pick it in the model list. Adding one is a row in the model table: see [Adding a local model](#adding-a-local-model).

**Video**

| Model | In Open Higgsfield |
|---|---|
| [MiniMax-H3](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/minimax_h3.md) | **In the app**, tested (`minimax/h3`) |
| [Wan 2.2 (TI2V 5B, T2V A14B, I2V A14B)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/wan.md) | **In the app**, not tested (`wan-2.2-ti2v-5b`, `wan-2.2-a14b`, `Wan2.2-I2V-A14B`) |
| [Wan 2.2 (S2V, FLF2V, VACE-Fun), Wan 2.1 (T2V, I2V, FLF2V), Wan 2.1 VACE](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/wan.md) | Engine only |
| [LTX-2.3](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/ltx2.md) | **In the app**, not tested (`ltx-2.3`) |
| [LTX-2.5](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/ltx2.md) | **In the app**, not tested (`ltx-2.5`) |
| [HunyuanVideo 1.5](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/hunyuan_video.md) | Engine only |
| [LingBot-Video](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/lingbot_video.md) | Engine only |

**Image**

| Model | In Open Higgsfield |
|---|---|
| [Z-Image (Turbo and full)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/z_image.md) | **In the app**: `z-image-turbo` (tested), `z-image` (not run) |
| [Z-Image L2P](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/z_image_l2p.md) | Engine only |
| [MiniMax-H3-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/minimax_h3_image.md) | Engine only |
| [P-H3-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/p_h3_image.md) | Engine only |
| [MOSS-Image-Base, MOSS-Image-SFT](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/moss_image.md) | Engine only |
| [FLUX.3 Image Klein, FLUX.3 Image Klein Base](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/flux3.md) | Engine only |
| [FLUX.2-klein, FLUX.2-dev](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/flux2.md) | Engine only |
| [FLUX.1 (dev, schnell)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/flux.md) | Engine only |
| [Qwen-Image-2.1](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/qwen_image_2.1.md) | Engine only |
| [Qwen-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/qwen_image.md) | Engine only |
| [Krea2](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/krea2.md) | Engine only |
| [Ideogram4](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/ideogram4.md) | Engine only |
| [PiD](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/pid.md) | Engine only |
| [Lens](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/lens.md) | Engine only |
| [Chroma, Chroma1-Radiance](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/chroma.md) | Engine only |
| [Anima](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/anima.md) | Engine only |
| [Boogu Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/boogu_image.md) | Engine only |
| [ERNIE-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/ernie_image.md) | Engine only |
| [Fibo 2.0](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/fibo2.md) | Engine only |
| [HiDream-O1-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/hidream_o1_image.md) | Engine only |
| [Iris-3B](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/iris.md) | Engine only |
| [LLaDA-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/llada_image.md) | Engine only |
| [LongCat Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/longcat_image.md) | Engine only |
| [Mage-Flow](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/mage_flow.md) | Engine only |
| [Ming-Image Design](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/ming_image.md) | Engine only |
| [MiniT2I](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/minit2i.md) | Engine only |
| [Nucleus-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/nucleus_image.md) | Engine only |
| [Ovis-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/ovis_image.md) | Engine only |
| [PixArt](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/pixart.md) | Engine only |
| [SeFi-Image](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/sefi_image.md) | Engine only |
| [SenseNova U1.5](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/sensenova_u1.md) | Engine only |
| [Stable Diffusion 3 / 3.5](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/sd3.md) | Engine only |
| [Stable Diffusion 1.x, 2.x, SDXL (and Turbo)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/sd.md) | **In the app**: `dreamshaper-8` (tested), `realistic-vision-v5.1`, `anything-v5`, `sdxl-base-1.0` (not run); 2.x and Turbo: engine only |

**Image editing**

| Model | In Open Higgsfield |
|---|---|
| [Qwen-Image-Edit, Qwen-Image-Edit 2509 (the Qwen Image Edit series)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/qwen_image_edit.md) | Engine only |
| [FLUX.1-Kontext-dev](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/kontext.md) | Engine only |
| [Qwen-Image-2.1, MiniMax-H3-Image, FLUX.2, FLUX.3 and MOSS-Image also edit with reference pictures](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/guides/edit.md) | Engine only |

**Upscaling**

| Model | In Open Higgsfield |
|---|---|
| [ESRGAN and MoSR](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/esrgan.md) | Engine only |
| [Kandinsky ImageSR 2.0](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/kandinsky_imagesr.md) | Engine only |
| [SeedVR2 (video)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/seedvr2.md) | Engine only |
| [RelayVSR (video)](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/models/relay_vsr.md) | Engine only |

## Command line and MCP (for developers and AI assistants)

`oh.py` is a small command line tool and an [MCP](https://modelcontextprotocol.io) server in one file. It talks to the
Open Higgsfield that is running on your computer (`python app.py`, or the desktop app), so everything it makes lands in
your library, with the API key and provider you already set up. There is nothing to install: Python 3.9 or newer, no
extra packages.

```bash
python oh.py models --kind video --search kling      # models and prices, cheapest first
python oh.py image "a red panda in a teacup" --aspect-ratio 1:1 -n 2 --out ./pictures
python oh.py image "put it on a beach" --ref photo.png            # edit with a reference picture
python oh.py upscale-image photo.png
python oh.py video "a red panda surfing" --model fal/kling-v4.0 --duration 5 --out ./clips
python oh.py video "the panda waves" --image panda.png            # image to video
python oh.py edit-video clip.mp4 "make it rain"                   # --photo person.png to bring someone in
python oh.py extend-video clip.mp4 "the panda waves" --duration 5
python oh.py upscale-video clip.mp4 --resolution 4k
python oh.py motion-control dance.mp4 person.png                  # the photo performs the video's moves
python oh.py remix clip.mp4 new-person.png [--mode swap]
python oh.py lip-sync --image face.png --text "Hello"             # or --audio speech.mp3, or --video clip.mp4 to dub
python oh.py face-swap clip.mp4 face.png --i-have-the-rights
python oh.py speech "Hello there" --voice nova                    # text to speech; `oh voices` lists the voices
python oh.py music "calm piano, rain" --instrumental              # a song; --lyrics "..." for vocals, --duration for the length
python oh.py change-voice me.m4a --voice jessica                  # say a recording in another voice
python oh.py clone-voice sample.wav --name "My voice" --i-have-the-rights   # a paid service, about $1.54
python oh.py voices --search narrator
python oh.py models --kind music                                  # also image, video, edit-video, extend-video, upscale-video, motion-control, remix, lip-sync, speech, voice-changer
python oh.py status <id>                                          # a job that was still running (exit code 3)
python oh.py history --limit 5
```

Files are paths on your computer (they are uploaded to your library) or links.

Add `--json` to any command for output a script can read. A video asks `Make this video ... for up to $X? [y/N]`
before it starts (`-y` skips the question); a video quoted above `OH_MAX_COST_USD` (default 5) is refused.

**Use it from an AI assistant.** Register `oh.py mcp` as a stdio MCP server; the assistant can then list models, make
pictures and videos, and look at your recent creations. The same price limit applies, so an assistant cannot start a
video above it.

```bash
# Claude Code
claude mcp add open-higgsfield -- python3 /path/to/Open-Higgsfield/oh.py mcp
```

```toml
# Codex: ~/.codex/config.toml
[mcp_servers.open-higgsfield]
command = "python3"
args = ["/path/to/Open-Higgsfield/oh.py", "mcp"]
```

```json
// Cursor (.cursor/mcp.json) and other clients that use mcpServers
{ "mcpServers": { "open-higgsfield": { "command": "python3", "args": ["/path/to/Open-Higgsfield/oh.py", "mcp"] } } }
```

Tools: `generate_image` (returns the pictures inline), `upscale_image`, `generate_video`, `edit_video`, `extend_video`,
`upscale_video`, `motion_control`, `remix_video`, `lip_sync`, `generate_music`, `face_swap` (each waits about 50 seconds, then hands back an id),
`text_to_speech`, `change_voice` and `clone_voice` (these answer at once), `check_video`, `list_models` and `recent_creations`. Pictures, videos and audio you pass are read from paths on your
computer and sent to your API provider, like the Add button in the app. `face_swap` and `clone_voice` need `i_have_the_rights`: only use a face or a voice you may use. A voice changer recording is priced by its length, and cloning a voice costs about $1.54 even if you never use it.

| Setting | Meaning |
|---|---|
| `OH_URL` | Where the app runs (default `http://127.0.0.1:8787`) |
| `OH_API_KEY`, `OH_PROVIDER` | Send a key and provider with each request (`videorouter`, `openrouter`, `vercel`, `imagineart`); by default the app uses its own |
| `OH_MAX_COST_USD` | Refuse a video quoted above this price (default 5) |

## Turn this into your own product

Open Higgsfield is MIT licensed: you can rebrand it and run it as your own AI studio.

- **Your branding.** Change the name, logo (`web/assets/logo.png`), colors (the CSS variables in `web/base.css`) and page titles, and serve it on your own domain or path (see [Hosted version](#hosted-version)).
- **Your customers' keys, nothing to bill.** In the hosted version each visitor pastes their own [VideoRouter](https://videorouter.sh/api-keys) key (or an OpenRouter, Vercel or ImagineArt one): their library stays theirs and the generations are billed to them. You run one small server and carry no model costs.
- **Charging your own customers.** The app has no accounts or billing, so put your own sign-in and payments in front of it. VideoRouter's [management API](https://videorouter.sh/docs/api-key-management) handles the rest: mint a key per customer with a daily, weekly or monthly spend cap, send each customer's id as `user` so their usage is attributed, and read usage per key or end user to bill them. You set the price and keep the margin; VideoRouter runs the models, the queue and the metering underneath.
- **All the studios are included**: Image, Video, Audio, lip sync, Workflows, AI Clipping, Vibe Motion, AI Influencer and more, in 9 interface languages.

## Hosted version

You can also run one copy for many people. Each visitor pastes their own API key; nothing is shared between visitors.

- A visitor's library and studios live in their own database, found by a keyed hash of their key. Nobody can list another visitor's library.
- Files get random names, so a link is only known to the person it was shown to.
- Nobody can generate or save anything before adding a key, and the server's own keys are never used for visitors.
- Each visitor gets a storage limit (`HOSTED_QUOTA_MB`, default 2048).
- Models on this computer are switched off.

```bash
docker build -t open-higgsfield-hosted .
docker run -p 8787:8787 -v oh-data:/data -e OH_TENANT_SECRET="$(openssl rand -hex 24)" open-higgsfield-hosted
```

To serve it under a path such as `/open-higgsfield`, set `OH_BASE_PATH` and have your proxy strip that prefix and pass the `Host` header through. Keep `OH_TENANT_SECRET` stable: changing it makes every visitor's library look empty.

## Your data

Everything is in `./data`: a SQLite index and the files themselves. Results are downloaded as soon as they are
ready, so they do not expire. Unfinished videos are collected while the app is running. Back up or move your
library by copying that folder.

When you use a local file as a reference, or clone or change a voice, it is sent to your API provider for that
request. Deleting a cloned voice removes it from this app; the provider's API offers no way to delete the clone
itself. Live voice changer sessions are not saved to the library.

The AI Agent and the studios can spend several generations for one request (a prompt writer, narration, many
pictures). The Agent asks before it generates; the studios show an estimate where one is available.

## Adding an API provider

Add one module to `providers/` that defines `provider = YourProvider()`. `providers/base.py` lists what it has to
do, and `providers/videorouter.py` is a complete example. With more than one provider, the key screen shows a
picker.

## Adding a local model

Add a row to the `MODELS` table in `localgen/__init__.py` under the key `local/<name>`. A row has a `label`, `creator`,
`license` (shown before the download), `kind` (`"image"` or `"video"`), `steps`, `cfg_scale`, and `files`: every file
the model needs, each with the engine argument that takes it (`role`), the Hugging Face `repo`, a pinned `revision`,
the `path`, the exact `size` and the `sha256`. Set `key` to the cloud catalog's key for the same model to make
**This computer** one of its hosts. Video rows can also set `frames`, `fps`, `negative`, `extra` (more engine
arguments), `modes` and `end_image`. Take the files and arguments from the model's
[stable-diffusion.cpp guide](https://github.com/leejet/stable-diffusion.cpp/tree/master/docs/models). Then run the model
on a GPU before you rely on it.

## Configuration

Environment variables, all optional (see `.env.example`):

| Variable | Default | |
|---|---|---|
| `VIDEOROUTER_API_KEY` | | Use this key instead of asking in the browser |
| `VIDEOROUTER_BASE_URL` | `https://videorouter.sh` | API server |
| `PORT` | `8787` | |
| `HOST` | `127.0.0.1` | Address to listen on |
| `DATA_DIR` | `./data` | Where your library is kept |
| `MODELS_DIR` | `./models` | Where local model files are kept |
| `SD_CLI` | `./engine/build/bin/sd-cli` | The program that makes videos on this computer |

This app is made for one person on their own computer. It has no user accounts: **anyone who can reach it can
see the library**, and can spend your credits if `VIDEOROUTER_API_KEY` is set. Do not put it on a public address
without your own sign-in in front of it.

The model lists in `providers/videorouter_*.json` are snapshots; new models appear when they are updated.

## License

[MIT](LICENSE). This is an independent project. It is not affiliated with, endorsed by or connected to
Higgsfield.
