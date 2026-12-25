# Agent Handoff Notes

These instructions are for future coding agents and maintainers working in this repository.

## Project intent

Local LLM Agent is a free, open-source, local-first desktop agent for tool-ready local models. It is intended for local edge-case and security testing. It must remain free of ads, analytics, tracking, paid gates, and remote service dependency.

The project is licensed under **GPL-3.0-or-later**; see `LICENSE`.

Public repository: <https://github.com/LeeRoySheep/local-llm-agent>

## Non-negotiable product constraints

- The default app intentionally has **no password login, account system, or session requirement**. Do not silently reintroduce authentication.
- The default agent intentionally has broad local authority when capabilities are enabled. Do not silently add sandboxes or per-action confirmation walls.
- Resource warnings are advisory, not hard blocks.
- Capability presets are the supported way to reduce power.
- Keep the server bound to `127.0.0.1` unless the user explicitly requests otherwise and understands the risk.
- Keep the Python backend dependency-light; it currently uses only the standard library.
- Keep the frontend plain HTML/CSS/JavaScript unless the maintainer explicitly approves a framework migration.

## Secrets and runtime files

Never commit or bundle these files:

- `.env`
- `.agent_state.json`
- `.agent_auth.json` if a legacy copy exists
- `.agent_workflow.jsonl` debug traces, which may contain prompts, tool output, paths, or secrets
- `workspace/` contents generated or created by the agent
- API tokens, password hashes, cookies, or other credentials

The app may read configuration from the repository during source runs and from `~/Library/Application Support/LocalLLMAgent/` when packaged. Do not copy real secrets into `dist/`, app bundles, git history, examples, screenshots, or logs.

## Important paths

- Backend: `app.py`
- Frontend: `static/index.html`, `static/app.js`, `static/style.css`
- macOS native wrapper: `macos/main.swift`
- iOS companion app: `ios/LocalLLMAgentMobile/` and `ios/project.yml`
- Build scripts: `scripts/build_mac_app.sh`, `scripts/build_dmg.sh`, `scripts/install_mac_app.sh`, `scripts/build_ios_app.sh`, `scripts/package_ios_simulator.sh`, `scripts/run_ios_simulator.sh`
- Tests: `tests/test_app.py`
- Roadmap/handoff list: `TODO.md`
- Source-run default agent workspace: `workspace/` (ignored by git)
- Installed local app: `/Applications/Local LLM Agent.app`
- Packaged runtime config and default workspace: `~/Library/Application Support/LocalLLMAgent/` and `~/Library/Application Support/LocalLLMAgent/workspace/`
- Packaged backend log: `~/Library/Logs/LocalLLMAgent.log`

## Verification commands

Run before committing functional changes:

```bash
make check
```

This currently runs:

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
swiftc -O -o /tmp/local-llm-agent-test macos/main.swift
```

For release packaging:

```bash
./scripts/build_dmg.sh
```

For the iOS Simulator companion app:

```bash
./scripts/build_ios_app.sh
./scripts/package_ios_simulator.sh
./scripts/run_ios_simulator.sh
```

Verify that app bundles do not contain secrets before publishing artifacts.

## Current architecture notes

- The backend is a `ThreadingHTTPServer` bound to `127.0.0.1:8765` by default.
- The macOS app is a native Swift/AppKit/WebKit shell that starts `app.py` as a child process.
- The iOS app is a native SwiftUI/WebKit companion that checks `/health` and displays the existing web UI. It does not run the Python backend on-device.
- The web UI and native shells can request `/api/server/stop` without login.
- There are 20 agent tools in four capability groups: files, web, shell, and system/process control.
- Capability settings are per-conversation runtime state and are not sandbox enforcement.
- Relative file paths, downloads, and shell working directories default to the configured workspace. The workspace is an organizational default, not a security boundary; absolute paths remain available.
- Debug workflow tracing is opt-in and writes local `.agent_workflow.jsonl` entries containing prompts, model snapshots, tool data, timestamps, sequences, and trace IDs; do not commit or share logs without review.
- Context length `0` is adaptive-by-model-size and resolves at load/request time; positive values are intentional manual overrides.
- LM Studio uses the OpenAI-compatible API plus LM Studio-specific model management endpoints.
- Ollama support uses local Ollama APIs and is optional.

## Remaining major work

Read `TODO.md` first when resuming. Major themes are:

1. GitHub release engineering and repository polish.
2. Ongoing license hygiene while preserving GPL-3.0-or-later; primary source files already have copyright/SPDX notices.
3. Physical iPhone/iPad pairing/signing and eventually standalone mobile runtime research.
4. Linux and Windows platform support.
5. Cross-platform CI and release artifacts.
6. UI tests, accessibility, persistent conversations, and stronger model-capability detection.

## Break/resume state

At the time this file was created, the maintainer intended to pause work. Before resuming, inspect live processes rather than assuming state:

```bash
pgrep -fl 'Local LLM Agent|app.py' || true
curl -sS --max-time 1 http://127.0.0.1:8765/health || true
```

To start again:

```bash
open "/Applications/Local LLM Agent.app"
```

or:

```bash
python3 app.py
```
