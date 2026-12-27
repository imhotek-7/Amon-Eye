# Security Policy

Amon-Eye is an educational camera lab with two server options: `[1] Start server on LAN`
binds Flask to `0.0.0.0` (localhost, phones and other devices on the same network) and
`[2] Start server on WAN` keeps Flask on `127.0.0.1` and exposes it through an automatic
cloudflared or ngrok tunnel. It is **not** a hardened or Internet-facing application: there
is no login.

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
  frames or control video recording. With `[1] Start server on LAN` (`0.0.0.0`) that includes
  every device on the same LAN; with `[2] Start server on WAN` it includes anyone who has the
  public tunnel link. The WAN local Flask server listens on `127.0.0.1` only, so the tunnel
  is the sole way in from outside — but it is still unauthenticated.
- **Self-signed HTTPS by default.** Browsers only allow camera capture (`getUserMedia`) on
  secure origins, so Amon-Eye serves HTTPS by default with a self-signed certificate
  (`certs/cert.pem`, `certs/key.pem`) and the browser shows a certificate warning once per
  device (Advanced → Proceed). Menu `[8]` switches back to plain HTTP. The self-signed
  certificate is for local labs only (private key kept in Git-ignored `certs/key.pem`, mode
  `600`) and does not prove the server's identity to third parties. A tunnel (Cloudflare
  Tunnel, ngrok) provides a publicly trusted certificate instead. If `openssl` is
  missing, Amon-Eye falls back to plain HTTP and warns that camera prompts will only work on
  `127.0.0.1`.
- **Tunnel traffic passes through a third party.** In WAN mode the browser talks to
  Cloudflare or ngrok, which terminate TLS and forward requests to the local Flask server.
  Those providers can therefore see the unencrypted page, camera frames and captured videos in
  transit, under their own terms. The generated public URL is unauthenticated and remains
  reachable until you press `Ctrl+C`.
- **Automatic tunnel client downloads.** `cloudflared` and `ngrok` are standalone Go binaries
  that pip cannot install. When missing, Amon-Eye downloads them over HTTPS from the official
  Cloudflare GitHub release and Equinox (ngrok) URLs into Git-ignored `.tools/`, makes them
  executable and runs them. No separate checksum is verified, so this trusts those official
  endpoints and the network path; pre-install the clients manually if you prefer.
- **ngrok authtoken.** The token is requested with hidden input and passed to
  `ngrok config add-authtoken`, which stores it in ngrok's own user configuration
  (`~/.config/ngrok/ngrok.yml`, outside this repository). Amon-Eye does not write or log it.
  The token is briefly visible in the process argument list while that command runs.
- **No request size limit.** Large uploads are accepted by Flask defaults.
- **Live stream in memory only.** Frames are not written to disk in live mode.
- **Approximate visitor data.** IP headers and the User-Agent are spoofable, and the
  geolocation lookup via `ip-api.com` is approximate.
- **Geolocation lookup is made over HTTP** for public IPs only.

LAN binding and any tunnel you start are intentional exposure. If you expose Amon-Eye
through a tunnel or on a public network, place authentication and rate limiting in front of
it, only share the link with people whose devices you are allowed to access, and press
`Ctrl+C` to stop the tunnel and local server as soon as you are done.

## Out of scope

- Attacks requiring local access to the machine running Amon-Eye.
- Issues that only occur after deliberately removing the ethical disclaimer or exposing
  the server beyond its intended LAN/WAN lab use.
- Social engineering of the person operating the tool.
