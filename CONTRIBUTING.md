# Contributing

Contributions are welcome. By submitting a contribution, you agree that it is provided under the project's GPL-3.0-or-later license.

## Before you start

- Keep the project small and local-first.
- Do not add advertisements, analytics, tracking, account requirements, or paid feature gates.
- Do not commit `.env`, API tokens, model files, or other secrets.
- Prefer Python standard-library solutions unless a dependency is clearly justified.
- Keep the app usable on macOS.

## Development setup

```bash
cp .env.example .env
python3 app.py
```

Edit `.env` with a local LM Studio token for interactive testing. Never commit the real file.

## Verification

Run these before submitting changes:

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile app.py
node --check static/app.js
```

If you change the macOS launcher, also run:

```bash
./scripts/build_mac_app.sh
./scripts/build_dmg.sh
bash -n scripts/install_mac_app.sh
```

and inspect the generated `dist/Local LLM Agent.app` bundle and DMG image.

## Style

- Follow the existing compact, dependency-light style.
- Handle errors at meaningful boundaries rather than wrapping every line.
- Do not remove existing comments unless they are wrong.
- Keep warnings advisory; resource warnings should not become hard blocks.
- Preserve the rule that only tool-use-ready models are selectable.

## Conduct

Be respectful, direct, and constructive. Focus on technical accuracy and user safety. Discrimination, harassment, and personal attacks are not acceptable.
