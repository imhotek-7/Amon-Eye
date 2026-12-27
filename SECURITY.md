# Security Policy

Amon-Eye is a local educational camera lab. It is designed to run on `127.0.0.1` for
learning and demonstration purposes, and it is **not** a hardened or Internet-facing
application.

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
  frames or control video recording.
- **No HTTPS.** Use a tunnel that terminates TLS or a local reverse proxy if encryption is
  needed.
- **No request size limit.** Large uploads are accepted by Flask defaults.
- **Live stream in memory only.** Frames are not written to disk in live mode.
- **Approximate visitor data.** IP headers and the User-Agent are spoofable, and the
  geolocation lookup via `ip-api.com` is approximate.
- **Geolocation lookup is made over HTTP** for public IPs only.

If you expose Amon-Eye through a tunnel or on a public network, place authentication and
rate limiting in front of it and only share the link with people you trust.

## Out of scope

- Attacks requiring local access to the machine running Amon-Eye.
- Issues that only occur after deliberately removing the ethical disclaimer or the local
  binding.
- Social engineering of the person operating the tool.
