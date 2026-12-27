# Security Policy

Amon-Eye is an educational camera lab. By default the Flask server binds to `0.0.0.0`
so phones and other devices on the same LAN (and tunnels) can reach it, and the local-only
`127.0.0.1` mode can be selected from the menu with `[7]`. It is **not** a hardened or
Internet-facing application: there is no login.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes (current) |

## Reporting a vulnerability

Please **do not** report security vulnerabilities in public issues.

Use GitHub's private vulnerability reporting:

1. Open the repository's **Security** tab.
2. Click **Report a vulnerability**.
3. Describe the issue, the steps to reproduce it and its potential impact.

Reports are reviewed on a best-effort basis. This is a personal educational project, so
there is no guaranteed response time.

## Known design limitations (not vulnerabilities)

The following are known and intentional for a local lab tool:

- **No web authentication.** Anyone who can reach the server can open `/`, `/live`, post
  frames or control video recording. With the default `0.0.0.0` binding, that includes
  every device on the same LAN; use `[7]` → `127.0.0.1` when you do not need LAN access.
- **No HTTPS by default.** Browsers only allow camera capture (`getUserMedia`) on secure
  origins, so another device (victim PC or phone) must open the page over HTTPS. Menu `[8]`
  enables an optional self-signed HTTPS server (`certs/cert.pem`, `certs/key.pem`); the
  browser shows a certificate warning once per device. The self-signed certificate is for
  local labs only (private key kept in Git-ignored `certs/key.pem`, mode `600`). A tunnel
  (Cloudflare Tunnel, Serveo, ngrok) provides a publicly trusted certificate instead.
- **No request size limit.** Large uploads are accepted by Flask defaults.
- **Live stream in memory only.** Frames are not written to disk in live mode.
- **Approximate visitor data.** IP headers and the User-Agent are spoofable, and the
  geolocation lookup via `ip-api.com` is approximate.
- **Geolocation lookup is made over HTTP** for public IPs only.

The default LAN binding and any tunnel you start are intentional exposure. If you expose
Amon-Eye through a tunnel or on a public network, place authentication and rate limiting in
front of it, only share the link with people whose devices you are allowed to access, and
switch back to `127.0.0.1` when you are done.

## Out of scope

- Attacks requiring local access to the machine running Amon-Eye.
- Issues that only occur after deliberately removing the ethical disclaimer or the bind
  address restriction.
- Social engineering of the person operating the tool.
