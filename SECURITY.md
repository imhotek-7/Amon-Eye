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
- **Self-signed HTTPS by default.** Browsers only allow camera capture (`getUserMedia`) on
  secure origins, so Amon-Eye serves HTTPS by default with a self-signed certificate
  (`certs/cert.pem`, `certs/key.pem`) and the browser shows a certificate warning once per
  device (Advanced → Proceed). Menu `[8]` switches back to plain HTTP. The self-signed
  certificate is for local labs only (private key kept in Git-ignored `certs/key.pem`, mode
  `600`) and does not prove the server's identity to third parties. A tunnel (Cloudflare
  Tunnel, Serveo, ngrok) provides a publicly trusted certificate instead. If `openssl` is
  missing, Amon-Eye falls back to plain HTTP and warns that camera prompts will only work on
  `127.0.0.1`.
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
