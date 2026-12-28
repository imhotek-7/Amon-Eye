<p align="center">
  <img src="assets/banner.svg" alt="Amon-Eye — educational camera lab" width="100%">
</p>

# Amon-Eye

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![Flask 3.x](https://img.shields.io/badge/Flask-3.x-000000.svg)](https://flask.palletsprojects.com/)
[![Platform: Linux / macOS](https://img.shields.io/badge/Platform-Linux%20%2F%20macOS-informational.svg)](#requirements)

**Amon-Eye** is an educational camera lab that shows, transparently, how a web page can
request access to a device's camera through the browser (`getUserMedia`) and what can be
done with the captured frames. It combines a terminal menu, a local Flask server, a camera
page and a live viewer page.

> [!WARNING]
> **Ethical use only.** Amon-Eye is meant to be used on **your own devices** or with the
> **explicit consent** of the person being filmed. No capture, recording or broadcast
> without consent. Any malicious use is illegal. The built-in camera page and the live viewer
> display an ethical disclaimer.

---

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [Capture modes](#capture-modes)
- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Templates](#templates)
- [Live stream guide](#live-stream-guide)
- [Configuration](#configuration)
- [HTTP API](#http-api)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Security and privacy](#security-and-privacy)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

---

## Overview

Amon-Eye is a small, self-contained lab for learning how browser camera access works:

- a **terminal menu** to start the server on the LAN or WAN, choose the capture mode, port,
  capture folder and showcase template;
- a **Flask server** started with `[1] Start server on LAN` on `0.0.0.0` (localhost and LAN)
  or with `[2] Start server on WAN` on `127.0.0.1` behind an automatic cloudflared/ngrok
  tunnel;
- a **camera page** that requests camera access with `getUserMedia` and sends frames
  according to the active mode;
- **HTTPS on by default** with a self-signed certificate (generated with `openssl`, toggle
  with menu `[8]`), so the camera prompt also appears on another device such as a victim
  PC or phone on the LAN;
- a **live viewer** page (`/live`) that displays the camera feed in near real time.

Captures stay on your machine: they are written to the local `captures/` folder (or kept in
memory for the live mode), and the terminal prints a clean, readable log of what happens.
The LAN server exposes the web pages to devices that can reach your machine; there is
**no login**, so anyone on your network can open them while the server runs. The WAN server
keeps Flask on `127.0.0.1` and only exposes the public tunnel link you share. External
requests are the optional approximate IP geolocation lookup (`ip-api.com`) and the automatic
official download of cloudflared/ngrok into `.tools/` when a tunnel client is missing.

The project is intentionally small and heavily commented, so it can be read and understood
by learners.

## Features

- **Three server modes**: image capture, video recording and live stream.
- **Terminal UI** with a block-letter banner, a line-by-line reveal, a light sweep and a
  smooth menu reveal (no loading progress bars).
- **Built-in templates**: default showcase, Christmas, Birthday and New Year — plus import
  of your own HTML page with automatic injection of the camera harness when missing.
- **LAN and WAN server options**: `[1] Start server on LAN` binds `0.0.0.0` and prints the
  LAN links; `[2] Start server on WAN` keeps a localhost server active, launches
  `cloudflared` or `ngrok` automatically and shows the generated public `https://` link (see
  [WAN mode](#wan-mode-built-in-tunnel)).
- **HTTPS enabled by default** (`[8]` toggles it off): generates a self-signed certificate
  covering `localhost` and the detected LAN IPs, serves the app over `https://` so camera
  prompts work on victim PCs and phones, and warns when `ufw` blocks the port. Falls back to
  plain HTTP with a clear message if `openssl` is missing.
- **Visible camera errors**: when the camera cannot start (for example on a plain HTTP LAN
  page), an on-page notice explains why instead of failing silently.
- **Live viewer** with a pulsing `LIVE` badge, placeholder, fullscreen and automatic
  reconnection.
- **Visitor log** in the terminal: IP address (supports `CF-Connecting-IP` and
  `X-Forwarded-For`), approximate location, operating system and browser.
- **No front-end framework**: plain HTML, CSS and vanilla JavaScript.
- **Smoke tests** covering every server mode without needing a camera or browser.

## Capture modes

Choosing **[1] Start server on LAN** (or **[2] Start server on WAN**) opens a mode submenu:

| Mode | Menu | What happens | Output |
|---|---|---|---|
| **Image capture** | `1` | The browser sends one JPEG frame per second (JSON + base64). | `captures/capture-YYYYMMDD-HHMMSS-ffffff.jpg` |
| **Video recording** | `2` | The browser records the camera stream with `MediaRecorder` and uploads a chunk every second. | `captures/video-YYYYMMDD-HHMMSS-ffffff.webm` (or `.mp4` when the browser records MP4) |
| **Live stream** | `3` | The browser sends small JPEG frames sequentially (~10 fps target) kept in memory. | Nothing on disk; watch at `/live` |

### Image capture

- 1 frame per second, 640×480 canvas, JPEG quality 0.8.
- The terminal prints one line per frame:
  `[capture] captures received -> capture-….jpg (total: N)`.

### Video recording

- Uses `MediaRecorder` with the best supported format (`video/webm;codecs=vp9`,
  `video/webm;codecs=vp8`, `video/webm`, then `video/mp4`).
- Chunks are uploaded in order and appended to the file on the server, so the video is
  already saved while recording.
- The terminal prints `[video] recording started -> …` and
  `[video] recording saved -> … (N bytes)`.

### Live stream

- Frames are 480×360, JPEG quality 0.55, sent as raw binary (`Content-Type: image/jpeg`)
  with no base64 overhead.
- The next frame is scheduled only after the previous upload finishes, so requests never
  pile up on slow networks or tunnels.
- Frames are kept in memory only — nothing is written to `captures/` in this mode.
- The terminal prints:
  `[live] viewer opened /live (mode: live)`.

## How it works

```text
┌──────────────────────────── Browser (camera page /) ────────────────────────────┐
│  getUserMedia({ video: true, audio: false })                                     │
│  GET /api/mode  ──►  {"mode": "images" | "video" | "live", …}                    │
│                                                                                  │
│  images: canvas → toDataURL(JPEG)   → POST /frame (JSON)                         │
│  live:   canvas → toBlob(JPEG)      → POST /frame (raw image/jpeg)               │
│  video:  MediaRecorder → Blob/base64 → POST /video/start, /video/chunk, stop     │
└──────────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌────────────────────────── Flask server (0.0.0.0:3333) ───────────────────────────┐
│  /            → serves templates/index.html and logs the visit                   │
│  /frame       → saves JPG (images) · stores in memory (live) · 409 (video)       │
│  /api/mode    → current mode + live stream settings                              │
│  /live        → serves templates/live.html                                       │
│  /stream      → MJPEG stream (multipart/x-mixed-replace) of the latest frame     │
│  /video/*     → creates/appends/closes the recording file                        │
└──────────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
                         captures/  (local files)  +  terminal log
```

The server is threaded, so the camera page, the live viewer and video uploads can run in
parallel. The latest live frame is shared safely with a `threading.Condition`, which wakes
streaming viewers as soon as a new frame arrives.

A few implementation notes:

- The camera page uses a hidden `<video id="preview">` and a hidden `<canvas id="snap">`;
  nothing is displayed by the default showcase page beyond the status strip.
- The live canvas is drawn at `LIVE_WIDTH × LIVE_HEIGHT` (default 480×360) and encoded with
  `canvas.toBlob()` to avoid base64 overhead.
- Video chunks are uploaded one at a time through a Promise queue so segments stay in order.
- `templates/index.html` is the page actually served; presets are copied over it from the
  menu.

## Requirements

- **Python 3.9+** with **Flask 3.x** (tested locally with Python 3.15 / Flask 3.1.3, and in CI
  with Python 3.12 and 3.13).
- A modern browser with `getUserMedia` support (Chrome, Chromium, Firefox, Edge, Safari).
- A webcam.
- Linux or macOS is recommended (the terminal uses ANSI escape codes; Windows Terminal
  supports them too).
- **`openssl`** (preinstalled on Arch and Kali) to generate the default self-signed HTTPS
  certificate. Without it Amon-Eye warns and falls back to plain HTTP.
- **`cloudflared`** for the recommended public HTTPS tunnel. **Kali does not ship it**, but
  Amon-Eye downloads the official binary automatically into `.tools/` on the first WAN use
  (no manual install needed; `pip` alone cannot install standalone binaries).
- **`ngrok`** (optional tunnel alternative): also downloaded automatically into `.tools/`;
  needs a free account and an authtoken that Amon-Eye asks for and saves with
  `ngrok config add-authtoken`.
- **Serveo is not recommended**: the free SSH relay is frequently down or blocked; the WAN
  menu uses `cloudflared` (no account) or `ngrok`.
- Node.js is only needed to run the optional JavaScript syntax check.

> `getUserMedia` requires a secure context. `https://` pages are accepted by browsers
> (including the built-in self-signed HTTPS once the warning is accepted); a plain HTTP LAN
> IP (`http://192.168.x.x` or `http://10.x.x.x`) is **not**, so no camera prompt ever appears
> there. Amon-Eye now serves HTTPS by default: open the printed `https://…` link and accept
> the self-signed certificate warning once. `openssl` is needed to generate the certificate;
> if it is missing, Amon-Eye falls back to HTTP and only `http://127.0.0.1` can prompt.

## Installation

```bash
git clone https://github.com/imhotek-7/Amon-Eye.git
cd Amon-Eye

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Or install Flask globally with your system package manager. On Arch Linux:

```bash
sudo pacman -S python-flask cloudflared
```

### External tools: HTTPS certificate and public tunnel

`pip install -r requirements.txt` installs **Flask only**: `cloudflared` and `ngrok` are
standalone Go binaries, not Python packages, so pip cannot install them. Amon-Eye handles
this for you:

- when you choose `[2] Start server on WAN` → `cloudflared` or `ngrok`, Amon-Eye checks
  `PATH` and `.tools/`; if the client is missing it downloads the **official binary** from
  Cloudflare or ngrok into `.tools/` (Git-ignored) with a progress bar, makes it executable
  and starts it;
- to pre-download both clients right after installation, run once:

```bash
python3 Amon-Eye.py --install-tools
```

`openssl` (preinstalled on Arch and Kali) generates the default self-signed HTTPS
certificate; without it Amon-Eye warns and falls back to plain HTTP.

Manual installation remains possible if you prefer a system-wide client (optional):

```bash
# Arch Linux
sudo pacman -S python-flask openssl cloudflared

# Kali / Debian: OpenSSL certificate tool
sudo apt update && sudo apt install -y openssl

# Kali / Debian: cloudflared from Cloudflare's official .deb release
curl -L -o /tmp/cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i /tmp/cloudflared.deb
cloudflared --version
```

For `ngrok`, create a free account, copy your authtoken from
<https://dashboard.ngrok.com/get-started/setup/linux>; the WAN menu asks for it at runtime
(`Enter your auth-token:`) and runs `ngrok config add-authtoken <token>` for you.

## Usage

```bash
python3 Amon-Eye.py
```

The terminal displays the animated banner and the main menu:

```text
[1] Start server on LAN (https://127.0.0.1:3333 + LAN links)
[2] Start server on WAN (cloudflared / ngrok public link)
[3] List captures
[4] Change port (current: 3333)
[5] Change capture directory (current: captures)
[6] Change template (current: Default - Hacking Environment)
[7] Import template (your own index.html)
[8] Toggle HTTPS (current: on - self-signed, needed for camera on other devices)
[a] About
[0] Exit
```

### Main menu options

| Option | Description |
|---|---|
| `1` | **Start server on LAN**: choose a capture mode, then start Flask on `0.0.0.0` (localhost + LAN links). Press `Ctrl+C` to stop. |
| `2` | **Start server on WAN**: choose `cloudflared` or `ngrok`, then a capture mode. Amon-Eye starts a localhost server on `127.0.0.1`, launches the tunnel automatically and prints the generated `https://…` public link. Press `Ctrl+C` to stop the tunnel and the local server together. |
| `3` | List the latest `.jpg`, `.webm` and `.mp4` files in the capture folder (last 10, sorted by name). |
| `4` | Change the server port (1024–65535). |
| `5` | Change the capture directory (`~` is expanded and the folder is created if needed). |
| `6` | Apply one of the built-in templates to `templates/index.html`. |
| `7` | Import your own `.html` file as the camera page (kept as-is). The camera harness is added automatically if missing. |
| `8` | Toggle the self-signed HTTPS server (on by default). HTTPS generates a fresh certificate covering `localhost` and the LAN IPs in `certs/` with `openssl`; disabling it switches to plain HTTP (local-only camera prompts). |
| `a` | Show the About section and social links. |
| `0` | Exit. |

### Starting a session

#### LAN mode (`[1] Start server on LAN`)

1. Run `python3 Amon-Eye.py`.
2. Press `1`, then choose a capture mode:
   - `1` — Image capture
   - `2` — Video recording
   - `3` — Live stream
3. Open the printed HTTPS link (`https://127.0.0.1:3333/` on the server machine, or
   `https://<LAN-IP>:3333/` on a phone or victim PC) and allow camera access. The browser
   warns about the self-signed certificate once: click **Advanced → Proceed** (Chrome,
   Chromium, Brave, Edge) or **Accept the Risk and Continue** (Firefox). Never use
   `127.0.0.1` on another device — it always means *that device itself*.
4. For the live mode, also open `https://127.0.0.1:3333/live` in another tab (or share
   `https://<LAN-IP>:3333/live` on the same Wi-Fi). Keep the camera page open on the device
   being filmed.
5. Press `Ctrl+C` in the terminal to stop the server.

#### WAN mode (`[2] Start server on WAN`)

1. Press `2`, then choose the tunnel:
   - `1` — `cloudflared` (no account, quick `https://….trycloudflare.com` link);
   - `2` — `ngrok` (Amon-Eye asks `Enter your auth-token:` and saves it with
     `ngrok config add-authtoken` in the background).
   - `0` — Back.
2. Choose the capture mode (`1` image, `2` video, `3` live).
3. If the client is missing, Amon-Eye downloads the official binary once into `.tools/`
   (with a progress bar). For ngrok, paste your free authtoken when prompted (input hidden).
4. Amon-Eye starts the local Flask server on `127.0.0.1:3333` (HTTPS by default), waits for
   it to be active, launches the tunnel, and prints:
   - `[ok] Local server active -> https://127.0.0.1:3333/`
   - `[ok] Public link  -> https://…/`
   - `[ok] Live viewer  -> https://…/live`
5. Open the **Public link** on any device (victim PC, phone, remote). The tunnel provides a
   trusted HTTPS certificate, so no self-signed warning appears on that public link.
6. Press `Ctrl+C` to stop both the tunnel and the localhost server; the port is freed
   immediately.

Captured files are written to `captures/`:

```bash
ls -lh captures/
```

## Templates

The page served on `/` is always `templates/index.html`. Built-in presets live in
`templates/presets/` and are copied to `templates/index.html` when selected with `[6]`:

| # | Preset | Description |
|---|---|---|
| 1 | Default - Hacking Environment | Original showcase page explaining the lab. |
| 2 | Merry Christmas | Festive page with falling snow. |
| 3 | Happy Birthday | Festive page with falling confetti. |
| 4 | Happy New Year | Festive page with twinkling stars. |

At startup, Amon-Eye compares `templates/index.html` with each preset to display the active
template in the menu. A manually edited or imported page is shown as `Custom`.

### Importing your own template

Choose `[6] Import template` and enter the path to an `.html` or `.htm` file, for example
`~/my-page.html`. Amon-Eye will:

- inject the hidden camera harness (`#preview` video, `#snap` canvas and
  `/static/camera.js`) if it is missing;
- warn you in amber when the harness was added automatically;
- leave the rest of your HTML untouched — no disclaimer is injected, because Amon-Eye
  does not know your page structure and could break it. Add your own ethical notice if you
  want one.

The following element IDs are part of the camera harness contract and should be kept if you
write your own template: `preview`, `placeholder`, `snap`, `startBtn`, `stopBtn`, `status`,
`captureStatus`. Only `preview` and `snap` are strictly required; the others are optional
and, when present, let the page display a camera status bar and Start/Stop buttons. Your
template can use the same `camera.js`; no extra front-end code is needed.

## Live stream guide

1. Start the server in **Live stream** mode (`1` → `3`).
2. Open the printed local HTTPS link (`https://127.0.0.1:3333/` or `https://<LAN-IP>:3333/`)
   on the device whose camera should be streamed, accept the certificate warning once and
   allow access. This page is the source.
3. Open `https://127.0.0.1:3333/live` in another tab or on another device (`https://<LAN-IP>:3333/live`).
   This page is the viewer.
4. To share the viewer over the Internet, expose the local server with a tunnel (see
   [Network access](#network-access-lan-and-internet)) and open `https://<your-tunnel>/live`.
   The camera page on `/` must stay open on the device being filmed. On the same Wi-Fi, open
   the printed LAN `/live` link instead (shown at startup).

> [!NOTE]
> Live frames are kept in memory and are not recorded. The viewer reconnects automatically
> every 2 seconds if the stream drops.

### Tuning the live stream

All live settings are constants at the top of `Amon-Eye.py` and are sent to the browser
through `/api/mode`:

| Constant | Default | Effect |
|---|---|---|
| `LIVE_INTERVAL_MS` | `70` | Minimum delay after an upload finishes before the next frame. |
| `LIVE_WIDTH` | `480` | Width of the live canvas in pixels. |
| `LIVE_HEIGHT` | `360` | Height of the live canvas in pixels. |
| `LIVE_QUALITY` | `0.55` | JPEG quality (0–1). Lower is lighter and faster. |

On a slow tunnel or Wi-Fi, lower `LIVE_QUALITY` (e.g. `0.45`), reduce the dimensions
(e.g. `320×240`) or increase `LIVE_INTERVAL_MS` (e.g. `100`), then restart the server.

## Network access (LAN and Internet)

Amon-Eye has two server options:

- **`[1] Start server on LAN`** binds to `0.0.0.0`, which listens on **every network
  interface** of the machine: loopback, Wi-Fi/Ethernet and VPN. The startup screen prints:

```text
[ok] Amon-Eye online  -> https://127.0.0.1:3333/
[ok] HTTPS on (self-signed): on each device click Advanced -> Proceed once, then the camera prompt appears.
[ok] LAN (same Wi-Fi) -> https://192.168.1.20:3333/
[!] LAN exposure is on: anyone on your network can open this page and /live (no login).
```

- **`[2] Start server on WAN`** binds the local Flask server to `127.0.0.1` only (it stays
  active on localhost for the tunnel) and exposes it through the tunnel you choose.

### WAN mode (built-in tunnel)

`[2] Start server on WAN` → `cloudflared` or `ngrok` handles everything in one session:

- **Cloudflared**: runs `cloudflared tunnel --url https://127.0.0.1:3333 --protocol http2
  --no-tls-verify` (HTTP target if you disabled HTTPS with `[8]`) and extracts the generated
  `https://….trycloudflare.com` link from its output.
- **Ngrok**: asks `Enter your auth-token:` (hidden input), saves it in the background with
  `ngrok config add-authtoken <token>`, then runs `ngrok http https://127.0.0.1:3333
  --log=stdout --log-format=logfmt --upstream-tls-verify=false` and extracts the generated
  `https://….ngrok-free.dev` (or `.ngrok.app`) link.
- **Missing clients are downloaded automatically** from the official sources into `.tools/`
  (no `pip` package exists for these Go binaries, and Kali does not ship `cloudflared`).
  Use `python3 Amon-Eye.py --install-tools` to pre-download both before starting.
- Both the local server and the tunnel run until you press `Ctrl+C`; both are then stopped
  and the port is released. The local server is verified active before the tunnel starts, so
  the public link never points to a dead localhost.
- The public link uses the tunnel's trusted HTTPS certificate (no self-signed warning for
  visitors); the `[!]` notice reminds you that it has **no login**.

### Camera prompt on another device (victim PC / phone)

Typical lab setup: Amon-Eye runs inside a Kali VM, and your Arch (or Windows) PC is the
victim that opens the page. A page opened over plain HTTP on another machine is **not** a
secure context, so the browser hides `getUserMedia` and **no camera prompt appears**. The
page now shows a red notice at the bottom explaining this. Two ways to get the real prompt:

**Option A — built-in HTTPS (default, local, no Internet):**

1. Install `openssl` on the machine running Amon-Eye (usually already present on Kali:
   `sudo apt install openssl`).
2. HTTPS is **already on by default** (`[8]` shows `current: on`). A fresh self-signed
   certificate valid for `localhost`, `127.0.0.1` and every detected LAN IP is generated in
   `certs/` each time the server starts. If you previously turned it off, press `[8]` to
   enable it again.
3. Start the server with `[1] Start server on LAN`. The printed links start with `https://`.
4. On the victim PC, open the printed **LAN** link, for example
   `https://192.168.1.20:3333/` (or `https://10.225.10.1:3333/` on a phone hotspot).
5. The browser warns about the self-signed certificate: click **Advanced → Proceed** (Chrome
   / Chromium / Brave / Edge) or **Advanced → Accept the Risk and Continue** (Firefox). The
   page loads and the browser asks for camera permission.
6. If the camera is still blocked, reset the camera permission for that origin in the browser
   site settings and reload.

> [!NOTE]
> The certificate is re-generated on each server start when HTTPS is on, so its validity
> always matches the current LAN IP. The key stays local (`certs/key.pem`, permission `600`,
> ignored by Git). To avoid the warning entirely, trust `certs/cert.pem` in the victim's
> browser/system trust store, or use Option B.
>
> On a phone, some mobile browsers are stricter with self-signed certificates even after
> "Proceed". In that case use Option B (HTTPS tunnel with a valid certificate).

**Option B — WAN mode (`[2] Start server on WAN`):**

The easiest path: press `[2]`, choose `cloudflared` (no account) or `ngrok` (authtoken
prompted), choose the capture mode, and open the printed **Public link** on the victim
device. Amon-Eye starts the localhost server and the tunnel automatically, downloads the
client into `.tools/` if missing, and stops both with `Ctrl+C`. See
[WAN mode](#wan-mode-built-in-tunnel). Manual tunnel commands are still documented in
[From the Internet with a tunnel](#from-the-internet-with-a-tunnel).

**Option C — Chrome flag (plain HTTP, test only):**

On the victim's Chrome/Chromium, open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`,
add the exact origin (for example `http://192.168.1.20:3333`), set it to **Enabled** and
relaunch the browser. Then the HTTP link can prompt for the camera too.

### From another device on the same LAN

- Open the printed **LAN link**, e.g. `https://192.168.1.20:3333/` (or `/live`) and accept
  the certificate warning once. `127.0.0.1:3333` only works on the machine running the
  server — on a phone it points to the phone itself. If HTTPS is off (`[8]`), the links are
  plain `http://` and no camera prompt can appear on another device.
- Amon-Eye only lists real network interfaces (loopback, VMware, libvirt, Docker and VPN
  bridges are skipped). When the computer uses a phone hotspot, the printed LAN address is
  the computer's address on that hotspot (e.g. `10.225.10.1`), not the phone's address.
- If the page does not load, check the firewall on the machine running Amon-Eye. With **ufw**
  active (default policy `DROP`), the terminal prints an amber warning that looks like:

  ```text
  [!] Firewall (ufw) seems to block TCP 3333: run 'sudo ufw allow 3333/tcp' so other devices can connect.
  ```

  Run the command once in a terminal on that machine (it asks for your password):

  ```bash
  # ufw (Debian/Ubuntu, and Omarchy/Arch when ufw is enabled)
  sudo ufw allow 3333/tcp
  # firewalld (Fedora/Arch with firewalld)
  sudo firewall-cmd --add-port=3333/tcp
  ```

  Tunnels such as Cloudflare Tunnel do **not** need this rule: they connect from the same
  machine to `127.0.0.1`.
- Check that both devices are on the same network or hotspot, and that the hotspot does not
  enable client isolation.
- **Phone camera:** a plain HTTP LAN page is not a secure context, so mobile browsers block
  `getUserMedia` there. Keep HTTPS on (the default) and open the printed `https://` LAN link,
  or use an HTTPS tunnel. A phone can *watch* `/live` over plain HTTP once the firewall
  allows the port, but to *use its camera* on `/` it must open the page through HTTPS.

### From the Internet with a tunnel (manual alternative)

The built-in WAN option (`[2]`) does this automatically. To run a tunnel manually, start
Amon-Eye with `[1] Start server on LAN` and use a second terminal:

```bash
# Cloudflare Tunnel (no account for a quick tunnel; install cloudflared first on Kali)
# Amon-Eye serves HTTPS by default, so cloudflared must skip the self-signed check.
cloudflared tunnel --url https://127.0.0.1:3333 --protocol http2 --no-tls-verify

# ngrok (free account + authtoken required: ngrok config add-authtoken <TOKEN>)
ngrok http https://127.0.0.1:3333
```

> Amon-Eye downloads `cloudflared`/`ngrok` automatically into `.tools/` when you use the
> WAN menu; for a manual install see [Installation](#installation). If you disabled HTTPS
> with `[8]` (or Amon-Eye fell back to HTTP because `openssl` is missing), target the plain
> HTTP server instead:
> `cloudflared tunnel --url http://127.0.0.1:3333 --protocol http2` or
> `ngrok http 127.0.0.1:3333`.
>
> Serveo is no longer recommended: its free SSH relay often fails or is blocked by networks.
> Prefer `cloudflared` (no account) or `ngrok`.

> [!TIP]
> `--protocol http2` makes Cloudflare Tunnel use TCP instead of QUIC/UDP, which is handy on
> phone hotspots and restrictive networks. Without it, if the log repeats
> `ERR Register tunnel error ... context deadline exceeded`, add `--protocol http2`.

Use the public `https://…` URL printed by the tunnel:

- camera page: `https://<tunnel-url>/` (works on phones because the tunnel provides HTTPS);
- live viewer: `https://<tunnel-url>/live`;
- keep `https://127.0.0.1:3333` (`--no-tls-verify`) as the tunnel target while HTTPS is on;
  the tunnel itself provides a publicly trusted certificate. The built-in WAN mode binds the
  local server to `127.0.0.1` and stops both on `Ctrl+C`.

Troubleshooting:

- Share the **tunnel URL**, never `http://127.0.0.1:3333` or `localhost` — those are only
  valid on your own machine.
- The tunnel command must be run **while the server is running** and target the same port
  (`3333` unless you changed it).
- If LAN devices work but tunnel visitors do not, restart the tunnel and check its terminal
  for errors (expired session, rate limit, firewall on the host). On a phone hotspot, add
  `--protocol http2` if Cloudflare logs `Register tunnel error ... context deadline exceeded`.
- Cloudflare Tunnel does not need a firewall rule for the Amon-Eye port: the tunnel process
  connects to `127.0.0.1` from the same machine, and ufw allows outgoing connections.
- **ngrok DNS timeout** (`dial tcp: lookup connect.ngrok-agent.com: i/o timeout`): this is a
  DNS/network problem, not an Amon-Eye or authtoken problem. Test with
  `getent ahostsv4 connect.ngrok-agent.com`; if it hangs, reconnect Wi-Fi/hotspot, switch DNS
  (for example `sudo resolvectl dns wlo1 9.9.9.9 1.1.1.1 && sudo resolvectl flush-caches`),
  or use `cloudflared` (`[2]` → `[1]`). Amon-Eye prints this hint once when it sees the error
  and keeps the tunnel retrying until `Ctrl+C`. The `failed to check for update` warning is
  harmless.
- If everything works locally but remote pages time out, make sure the tunnel runs on the
  same machine and targets the right scheme (`https://127.0.0.1:3333` with
  `--no-tls-verify` for cloudflared while HTTPS is on, `http://127.0.0.1:3333` if you
  disabled `[8]`). For ngrok, use `ngrok http https://127.0.0.1:3333` while HTTPS is on and
  `ngrok http 127.0.0.1:3333` when it is off; add `--upstream-tls-verify=false` if ngrok
  complains about the self-signed certificate. A manual tunnel in Docker or on another
  machine needs a LAN-bound server (`[1]`).
- A tunnel is a public URL with **no authentication**: anyone with the link can open `/`,
  `/live` and send frames. Share it only with people who consented, stop the tunnel when
  done, and use WAN mode (localhost-only server) or `[1]` only when needed.

## Configuration

| Setting | Location | Default |
|---|---|---|
| Server mode | `MODE` in `Amon-Eye.py` | `"images"` |
| Port | `PORT` in `Amon-Eye.py` (or menu `[4]`) | `3333` |
| LAN bind address | `BIND_HOST` in `Amon-Eye.py` (`[1] Start server on LAN`) | `0.0.0.0` |
| WAN local address | `WAN_LOCAL_HOST` in `Amon-Eye.py` (`[2] Start server on WAN`) | `127.0.0.1` |
| Auto-downloaded tunnel tools | `TOOLS_DIR` in `Amon-Eye.py` | `.tools/` (Git-ignored) |
| HTTPS (self-signed) | `HTTPS_ENABLED` in `Amon-Eye.py` (or menu `[8]`) | `True` |
| Certificate files | `CERT_DIR`, `CERT_FILE`, `KEY_FILE` in `Amon-Eye.py` | `certs/cert.pem`, `certs/key.pem` |
| Capture folder | `CAPTURE_DIR` in `Amon-Eye.py` (or menu `[5]`) | `captures` |
| Social links | `YOUTUBE_URL`, `WHATSAPP_URL`, `DISCORD_URL` in `Amon-Eye.py` | — |
| Templates | `templates/presets/` | 4 presets |
| Served page | `templates/index.html` | Default - Hacking Environment preset |

## HTTP API

| Method | Route | Description | Response |
|---|---|---|---|
| `GET` | `/` | Camera page (logs the visitor). | HTML |
| `GET` | `/api/mode` | Active mode and live settings. | JSON |
| `POST` | `/frame` | Receives a frame: JSON data URL (images) or raw JPEG body (live). | JSON |
| `GET` | `/live` | Live viewer page. | HTML |
| `GET` | `/stream` | MJPEG stream of the latest live frame. | `multipart/x-mixed-replace` |
| `POST` | `/video/start` | Starts a recording file. Body: `{"mime": "video/webm;…"}`. | JSON |
| `POST` | `/video/chunk` | Appends a base64 chunk. Body: `{"chunk": "…"}`. | JSON |
| `POST` | `/video/stop` | Closes the current recording. | JSON |

Example `/api/mode` response:

```json
{
  "mode": "live",
  "live_interval_ms": 70,
  "live_width": 480,
  "live_height": 360,
  "live_quality": 0.55
}
```

Status codes: `200` success, `400` invalid input, `409` action not allowed in the current
mode (image frame in video mode, chunk without an active recording), `500` unexpected error.

## Project structure

```text
Amon-Eye/
├── Amon-Eye.py                 # Flask server, terminal menu, templates and visitor log
├── requirements.txt            # Python dependencies (Flask)
├── LICENSE                     # MIT License
├── README.md                   # Project documentation
├── CHANGELOG.md                # Release history
├── CONTRIBUTING.md             # Contribution guide
├── SECURITY.md                 # Security policy and known limitations
├── CODE_OF_CONDUCT.md          # Community guidelines
├── assets/
│   └── banner.svg              # README banner
├── captures/                   # Local captures (Git-ignored, except .gitkeep)
├── certs/                      # Generated self-signed HTTPS cert/key (Git-ignored)
├── .tools/                     # cloudflared/ngrok downloaded on first WAN use (Git-ignored)
├── static/
│   ├── camera.js               # Camera capture logic for the three modes
│   ├── logo.svg                # Eye of Horus + "Amon-Eye" wordmark (white + red)
│   ├── eye.svg                 # Eye of Horus favicon
│   ├── style.css               # Shared styles (camera page, live viewer)
│   └── site.js                 # Legacy unused script
├── templates/
│   ├── index.html              # Page served on / (default showcase preset)
│   ├── live.html               # Live viewer page (/live)
│   └── presets/
│       ├── default.html
│       ├── christmas.html
│       ├── birthday.html
│       └── new_year.html
├── tests/
│   └── test_smoke.py           # Server smoke tests (no camera required)
└── .github/
    ├── workflows/ci.yml        # Syntax checks and smoke tests
    ├── ISSUE_TEMPLATE/         # Issue forms
    └── PULL_REQUEST_TEMPLATE.md
```

## Testing

The test suite uses Flask's test client and does not need a camera, a browser or network
access:

```bash
python3 -m unittest discover -s tests -v
```

Additional checks (also run in CI):

```bash
python3 -m py_compile Amon-Eye.py
node --check static/camera.js
```

## Security and privacy

Amon-Eye is a **local educational tool**, not a hardened server. Important points:

- The server listens on `0.0.0.0` (LAN) by default and has **no authentication**. Anyone on
  the same network can open `/`, `/live`, watch the stream or post data while it runs.
  Use `[2] Start server on WAN` (localhost-only Flask + tunnel) when you do not want to
  expose the page on the LAN.
- If you expose it through a tunnel, anyone with the link can do the same from anywhere.
  Put an authentication layer in front of it if needed, and stop the tunnel after use.
- On plain HTTP LAN pages, browsers block camera access (`getUserMedia` needs HTTPS or
  `localhost`). Enable `[8]` HTTPS (self-signed, browser warning once) or use an HTTPS
  tunnel, and only on devices you own or with explicit consent.
- HTTPS mode uses a **self-signed certificate** generated locally in `certs/` (private key
  `certs/key.pem`, Git-ignored, mode `600`). It encrypts the lab traffic but does not prove
  the server's identity to third parties; do not reuse it outside a lab.
- Captures in `captures/` are stored unencrypted on your disk.
- Geolocation sends the visitor's IP to `ip-api.com` over HTTP; results are cached in memory.
  Local and private IPs are never sent and are shown as `Local network`.
- The User-Agent, IP headers and geolocation are approximate or spoofable.
- Imported templates are served as-is: only import HTML you trust.

Please report security issues privately as described in [SECURITY.md](SECURITY.md).

## Roadmap

- [ ] Optional launch password (stored as a local hash).
- [ ] WebRTC live streaming option for lower latency and higher frame rate.
- [ ] Capture folder rotation and cleanup helpers.
- [ ] Request size limit and stricter input validation.
- [ ] Player quality selector on the live viewer.
- [ ] Automated screenshots in the README.

## Contributing

Contributions are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue
or a pull request. In short:

- keep the tool strictly educational and consent-based;
- keep the ethical disclaimer on the built-in pages;
- run the tests and syntax checks before submitting;
- write code comments and user-facing text in English.

## License

Amon-Eye is released under the [MIT License](LICENSE) — free to use, modify and share, with
attribution and no warranty.

## Author

**Imhotek7 — The Architect**

- YouTube: <https://www.youtube.com/@Imhotek7>
- WhatsApp community (Les Architectes): <https://chat.whatsapp.com/GPCe3d3OgPG4gzY1g155ZD>
- Discord (Les Architectes): <https://discord.gg/xQjdqTBzGs>

Designed and maintained by Imhotek7.
