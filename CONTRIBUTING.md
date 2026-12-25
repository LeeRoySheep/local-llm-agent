# Contributing

Contributions are welcome. By submitting a contribution, you agree that it is provided under the project's GPL-3.0-or-later license.

## Before you start

- Keep the project small and local-first.
- Do not add advertisements, analytics, tracking, remote account requirements, or paid feature gates.
- Do not commit `.env`, `.agent_auth.json`, API tokens, password hashes, model files, or other secrets.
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
bash -n scripts/build_mac_app.sh
bash -n scripts/build_dmg.sh
bash -n scripts/install_mac_app.sh
bash -n scripts/build_ios_app.sh
bash -n scripts/package_ios_simulator.sh
bash -n scripts/run_ios_simulator.sh
```

If you change the native macOS wrapper, also compile it and inspect the generated bundle:

```bash
swiftc -O -o /tmp/local-llm-agent-test macos/main.swift
./scripts/build_mac_app.sh
./scripts/build_dmg.sh
```

and inspect the generated `dist/Local LLM Agent.app` bundle and DMG image.

If you change the iOS companion app, regenerate the Xcode project when `ios/project.yml` changes and build the Simulator target:

```bash
(cd ios && xcodegen generate --spec project.yml)
./scripts/build_ios_app.sh
```

For release artifacts, use `./scripts/package_ios_simulator.sh` and inspect both the zip and its SHA-256 checksum.

The generated `ios/LocalLLMAgentMobile.xcodeproj` is committed so XcodeGen is optional for normal builds.

## Style

- Follow the existing compact, dependency-light style.
- Handle errors at meaningful boundaries rather than wrapping every line.
- Do not remove existing comments unless they are wrong.
- Keep warnings advisory; resource warnings should not become hard blocks.
- Preserve the rule that only tool-use-ready models are selectable.

## Conduct

Be respectful, direct, and constructive. Focus on technical accuracy and user safety. Discrimination, harassment, and personal attacks are not acceptable.
