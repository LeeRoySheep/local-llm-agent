# Project TODO and Roadmap

This file is the handoff list for continuing Local LLM Agent after a break. It describes intentional remaining work; it is not a list of current blockers.

## Current status

- Version: `0.6.0`
- macOS native Swift/WebKit app exists and is installed locally at `/Applications/Local LLM Agent.app`
- iOS/iPadOS SwiftUI/WebKit companion app exists, builds for the Simulator, and connects to the Mac backend
- Python standard-library backend exposes 20 local tools
- Relative file and shell work defaults to a configurable workspace; absolute paths remain available by design
- Help/About includes a guided setup tour, GPL/repository information, PayPal donation link, and opt-in local workflow tracing
- LM Studio and Ollama scanning/loading support exists
- Password login has intentionally been removed
- License file exists: GPL-3.0-or-later
- Project is local-only and has no ads, analytics, tracking, paid gates, or remote service dependency
- Public repository: <https://github.com/LeeRoySheep/local-llm-agent>
- Repository description/topics, issue templates, pull-request checklist, and tag-driven release workflow exist
- `v0.6.0` is published as the latest GitHub release with macOS, iOS Simulator, and checksum assets
- The `v0.6.0` tag-driven release workflow completed successfully
- `main` branch protection requires pull requests, successful `macos` verification, resolved conversations, and applies to administrators; force pushes and branch deletion are disabled

## Immediate next steps

1. Confirm the public repository display and release download experience from a clean machine or browser profile.
2. For future versions, update `VERSION` and `CHANGELOG.md`, merge through a protected pull request, push the matching `v*` tag, and monitor the release workflow.

## Open-source license work

The project already uses **GPL-3.0-or-later** in `LICENSE`, and primary source/build/test files already carry copyright and SPDX license notices. Remaining licensing work:

- Keep notices updated when adding new source files.
- Audit every future dependency for GPL-compatible licensing before adding it.
- Decide whether GPL-3.0-or-later remains the final license before outside contributors arrive; changing licenses becomes harder after external contributions.
- Add a concise license notice to the macOS About panel or app metadata if an About panel is added.
- Keep the project policy explicit: no ads, analytics, tracking, paid unlocks, or remote service dependency.

## All-platform versions

macOS is packaged, and the first iOS/iPadOS companion phase builds for the Simulator. Full cross-platform versions still require the following work:

### Shared backend/frontend

- Audit path handling for Windows and Linux compatibility.
- Replace or abstract macOS-specific Application Support paths with per-platform config directories.
- Test shell-command execution differences on macOS, Linux, and Windows.
- Keep the backend Python-standard-library-only where feasible.
- Add automated tests that run on macOS, Ubuntu, and Windows in CI.

### Linux

- Create a Linux launcher and desktop entry.
- Package as an AppImage, `.deb`, or both.
- Test LM Studio Linux integration and Ollama Linux integration.
- Document Linux-specific Python and browser requirements.

### Windows

- Create a Windows launcher or native shell wrapper.
- Decide how to package/embed Python or document a Python requirement.
- Package as an installer or portable `.zip`.
- Test paths, process control, shell commands, line endings, and browser launching.
- Document Windows security implications clearly.

### iOS and iPadOS

- Phase 1 is built: native SwiftUI/WebKit companion app, Simulator build, backend URL setting, health status, reload, and Stop Server control.
- Test the physical iPad Pro 11-inch target with `AGENT_HOST=0.0.0.0` on a trusted network only.
- Add an easier LAN discovery/pairing flow for physical devices.
- Add a native iOS chat/API client instead of relying only on `WKWebView`.
- Add physical-device signing instructions and a selectable development team.
- Evaluate standalone on-device inference separately; iOS cannot provide the desktop agent's unrestricted shell/process/file-system tools.
- Review GPLv3 versus App Store/TestFlight distribution requirements before store distribution.

### Android

- No Android app exists yet.
- Decide between a companion client to the desktop backend and a standalone reduced-capability app.
- Evaluate embedded Python, Kotlin/Rust backend options, and mobile-safe tool boundaries.

### Release engineering

- Build artifacts in CI for macOS, Linux, Windows, and iOS Simulator.
- Publish checksums for every artifact.
- Consider macOS signing/notarization if the project gains users.
- Consider Windows signing only if there is a legitimate certificate and release process.

## Product and safety work

- Preserve the current no-login design by default; do not silently reintroduce authentication.
- If a future network-access mode is added, make any protection explicitly opt-in and clearly documented.
- Keep resource warnings advisory rather than hard blocks.
- Add a clearer in-app warning describing what each capability preset permits.
- Add a first-run safety acknowledgement only if it does not become a hard gate or authentication mechanism.
- Consider optional per-conversation transcripts/export while keeping local-only storage.

## Agent capability work

- Improve tool-use-ready model detection; current filtering depends on provider metadata.
- Add structured tool-call repair/retry guidance for weaker local models.
- Add cancellation for long-running model generation where provider APIs support it.
- Add safer process-inspection filtering and clearer background-job cleanup.
- Improve workspace management with clearer project switching, workspace previews, or multiple named workspaces without weakening broad local authority.

## UX work

- Persist multiple conversations locally if desired.
- Add conversation search/export.
- Improve Markdown/code-block presentation and copying.
- Add keyboard shortcuts and accessibility audits.
- Add a compact tool-activity timeline.
- Improve error messages when LM Studio/Ollama are unavailable.

## Quality and verification

- Add browser/UI end-to-end tests.
- Add integration tests with a mock LM Studio/Ollama server so CI does not require real models.
- Keep `make check` fast and dependency-free.
- Expand tests around state migration, path handling, model scanning, and shutdown behavior.
- Test upgrades from older runtime state directories.

## Break/resume checklist

Before a break:

1. Stop the app with **Stop & Quit** or `/api/server/stop`.
2. Confirm port `8765` is closed.
3. Unload local models if memory should be freed.
4. Do not delete runtime `.env` or `.agent_state.json` unless intentionally resetting configuration.

To resume:

```bash
cd /path/to/local-llm-agent
open "/Applications/Local LLM Agent.app"
```

or run from source:

```bash
python3 app.py
```

Then open `http://127.0.0.1:8765`, scan models, and load the desired tool-ready model.
