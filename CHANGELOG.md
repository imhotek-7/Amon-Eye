# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `Bind address` setting (`BIND_HOST`, default `0.0.0.0`) and menu option `[7]` to switch
  between LAN exposure (`0.0.0.0`) and local-only mode (`127.0.0.1`).
- Startup links for this machine and every detected LAN address, plus a phone/tunnel HTTPS
  reminder and an amber warning when LAN exposure is on.
- `X-Accel-Buffering: no` header on `/stream` so proxies and tunnels forward live frames
  without buffering.
- Smoke tests for the default LAN binding, bind address switching and LAN IP detection.
- README section on LAN and Internet access (tunnels, firewall, secure-context rules).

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
