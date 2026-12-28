# Contributing to Amon-Eye

Thanks for taking the time to improve Amon-Eye! This project is an educational camera lab,
so contributions must stay transparent, consent-based and safe.

## Code of conduct

By participating, you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to contribute

- Report bugs or unexpected behavior using the bug report issue form.
- Suggest improvements using the feature request issue form.
- Improve the documentation, templates or comments.
- Submit a pull request with a focused fix or feature.

## Ground rules

- **Educational and ethical purpose only.** Do not add stealth, persistence, credential
  theft, evasion, or any feature designed to capture someone without consent.
- **Keep the ethical disclaimer** on the built-in pages (imported templates are left as-is).
- **Do not commit captures, personal data, secrets or tokens.** The `captures/` folder is
  Git-ignored for this reason.
- **English only** in code, comments, UI and documentation.
- **Keep it simple.** Amon-Eye is a small single-file Flask app with vanilla JavaScript; avoid
  adding heavy dependencies or build steps.

## Development setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Checks before submitting

```bash
python3 -m py_compile Amon-Eye.py
node --check static/camera.js
python3 -m unittest discover -s tests -v
```

The `Amon-Eye.py` script follows a strict comment style: one English comment above each line
of code explaining what it does. Keep that style when editing the file.

## Pull requests

1. Fork the repository and create a branch from `main`:
   `git checkout -b fix/short-description`.
2. Make a focused change — one topic per pull request.
3. Add or update tests when server behavior changes.
4. Run the checks above.
5. Open the pull request and describe what changed and why.

By submitting a contribution, you agree that it is released under the project's
[MIT License](LICENSE).
