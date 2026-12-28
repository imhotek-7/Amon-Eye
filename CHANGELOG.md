# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- **Imported templates are kept as-is**: Amon-Eye no longer injects an ethical disclaimer
  into imported HTML, because the template structure is unknown and the insertion could
  break the page. Only the camera harness is still added when missing.

### Added

- **Brand logo**: the Eye of Horus followed by `Amon` in white and `-Eye` in red now appears
  in the page headers (default showcase, live viewer and every preset), the README banner
  carries the same wordmark, and the Eye of Horus is used as the SVG favicon. The terminal
  menu keeps its 100% ASCII banner, with `Amon` in white, `Eye` in red and an animated
  highlight sweep.
- **WAN server option** (`[2] Start server on WAN`): opens a tunnel submenu
  (`cloudflared` / `ngrok`), chooses the capture mode, starts Flask on `127.0.0.1` in a
  background thread (localhost stays active), launches the selected tunnel, parses and prints
  the generated public `https://…` link (camera `/` and `/live`), and stops both the tunnel
  and the local server on `Ctrl+C`.
- **Automatic tunnel client download**: `cloudflared` and `ngrok` are downloaded from their
  official URLs into `.tools/` (Git-ignored) when missing, with a progress indicator, because
  `pip` cannot install standalone Go binaries and Kali does not ship `cloudflared`.
  `python3 Amon-Eye.py --install-tools` pre-downloads both.
- **Ngrok authtoken flow**: prompts `Enter your auth-token:` (hidden input), saves it in the
  background with `ngrok config add-authtoken <token>` and then starts the tunnel with
  `--log=stdout --log-format=logfmt` and `--upstream-tls-verify=false` for the self-signed
  local HTTPS server.
- Main menu split into `[1] Start server on LAN` and `[2] Start server on WAN`; the separate
  bind-address option is removed (LAN = `0.0.0.0`, WAN = `127.0.0.1`) and the remaining
  options are renumbered (`[3]` captures, `[4]` port, `[5]` capture folder, `[6]` template,
  `[7]` import template, `[8]` HTTPS).
- **Tunnel DNS failure hint**: when ngrok/cloudflared logs a DNS lookup timeout or missing
  host, Amon-Eye prints once how to test DNS, switch DNS servers, reconnect Wi-Fi or fall back
  to cloudflared, while the tunnel keeps retrying.
- Smoke tests for the LAN/WAN menu, tunnel submenu, tunnel command flags (HTTPS/HTTP),
  public URL parsing for cloudflared/ngrok, ngrok token configuration, DNS hint detection and
  local `.tools` lookup.

- `BIND_HOST` setting (default `0.0.0.0`) for LAN exposure, now driven by the dedicated
  `[1] Start server on LAN` option; WAN sessions use `WAN_LOCAL_HOST = 127.0.0.1`.
- Startup links for this machine and every detected LAN address, plus a phone/tunnel HTTPS
  reminder and an amber warning when LAN exposure is on.
- `X-Accel-Buffering: no` header on `/stream` so proxies and tunnels forward live frames
  without buffering.
- Startup warning when **ufw** is enabled and seems to block the server port, with the exact
  `sudo ufw allow <port>/tcp` command to run.
- Smoke tests for the LAN binding, LAN IP detection and local `.tools` lookup.
- README section on LAN and Internet access (tunnels, firewall, secure-context rules).
- Self-signed **HTTPS mode enabled by default** (menu `[8]` toggles it off, `HTTPS_ENABLED`):
  generates `certs/cert.pem` and `certs/key.pem` with `openssl` (SAN covers `localhost`,
  `127.0.0.1`, every detected LAN IP and the hostname), serves Flask over TLS and prints
  `https://` links. This makes the `getUserMedia` camera prompt appear on another device
  (victim PC) on the LAN, with a one-time browser certificate warning. If `openssl` is
  missing, the server falls back to plain HTTP with a clear warning.
- Visible on-page notice (`#cameraNotice`) when the camera cannot start, even in templates
  without a `status` element; clearer secure-context error message in `camera.js`.
- HTTPS smoke test generating and loading the certificate/key pair.

### Changed

- Documented external tools in `requirements.txt` and README: `cloudflared` is **not**
  preinstalled on Kali, with copy-paste install commands for Kali (.deb) and Arch (pacman);
  `ngrok` setup (free authtoken) and the HTTPS upstream command
  `ngrok http https://127.0.0.1:3333` are documented too. Serveo is marked as not
  recommended because its free SSH relay is unreliable.
- The LAN startup screen now points to `[2] Start server on WAN` for public sharing instead
  of printing manual tunnel commands; tunnel commands are built automatically by the WAN
  session (`tunnel_command()`).
- LAN address detection now lists only real network interfaces and skips loopback, VMware,
  libvirt, Docker and VPN bridges; the default-route address is shown first.
- The startup screen no longer shows the `[boot]`/`[core]` loading progress bars; the
  banner reveal, light sweep and menu reveal are kept.
- Clearer camera error message when the page is not a secure context.
- The default template served on `/` is again **Default - Hacking Environment** (not the
  Christmas preset).
- HTTPS is now on by default, so victim PCs and phones get the camera prompt without
  pressing `[8]` first; plain HTTP remains available through `[8]` or the fallback when
  `openssl` is unavailable.

### Fixed

- Other devices on the LAN could not open the server because Flask only listened on
  `127.0.0.1`.

### Planned

- Optional launch password stored as a local hash.
- WebRTC live streaming option.
- Capture folder rotation and cleanup helpers.
- Request size limit and stricter input validation.

## [0.1.0] - 2026-12-27

### Added

- Flask server bound to `127.0.0.1` with a page camera served on `/`.
- Three server modes selected from a submenu when starting the server:
  - **Image capture**: one JPEG per second saved to `captures/`.
  - **Video recording**: `MediaRecorder` WebM/MP4 recording uploaded chunk by chunk.
  - **Live stream**: in-memory JPEG frames viewable at `/live`.
- Live viewer page with pulsing `LIVE` badge, fullscreen, placeholder and automatic
  reconnection.
- Live stream optimizations: sequential frame uploads, raw JPEG transport via `toBlob`,
  480×360 frames at quality 0.55, 70 ms interval, and a `threading.Condition` waking
  `/stream` viewers instantly.
- Animated terminal menu, block-letter banner and light sweep.
- Visitor log with IP address, approximate location (`ip-api.com`), OS and browser.
- Built-in templates: Default, Merry Christmas, Happy Birthday and Happy New Year.
- Template import with automatic injection of the ethical disclaimer and camera harness.
- `About` section with author bio and social links.
- Ethical disclaimer on every page, describing the three modes, local storage and visitor
  logging.
- Smoke tests covering all server modes and CI workflow.

[Unreleased]: https://github.com/Imhotek7/Amon-Eye/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Imhotek7/Amon-Eye/releases/tag/v0.1.0
