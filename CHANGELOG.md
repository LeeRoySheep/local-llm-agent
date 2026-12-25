# Changelog

All notable project changes are documented here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses simple semantic versioning.

## [Unreleased]

## [0.6.0] - 2026-12-25

### Added

- Configurable agent workspace used for relative file paths, downloads, and shell working directories
- Guided first-run tour covering model setup, workspace, capabilities, chat, and shutdown
- Opt-in local JSONL workflow debugging with timestamps, sequence numbers, trace IDs, prompts, model requests/responses, tool calls/results, and errors
- Help/About panel with repository, GPL policy, debug controls, and PayPal donation link
- Adaptive context-length mode (`0`) that chooses smaller default windows for memory-heavy models while allowing positive manual overrides; existing states using the former 65536 default migrate to adaptive
- Reasoning/thinking setting with agent-safe off default and provider-specific controls for Ollama and LM Studio
- Provider reasoning output and token/duration metadata in opt-in workflow traces
- Tag-driven GitHub release workflow that builds, verifies, checksums, and publishes macOS and iOS Simulator artifacts
- GitHub issue templates and a pull-request checklist for open-source contributions
- SHA-256 checksum generation for release artifacts, including an AppleDouble-free iOS Simulator zip

### Fixed

- New standalone agent projects no longer default to writing inside the application source repository
- Removed a duplicate unreachable return in capability-state handling
- Model-load responses now return the persisted active configuration instead of `null`
- Added a web UI favicon so browsers no longer log a missing-favicon error
- Added a deterministic Xcode toolchain preflight for iOS/macOS/Xcode requests and strengthened the agent instruction to verify local tools before giving installation advice
- The system prompt now requires truncation-aware follow-up instead of guessing missing file or command output

### Validation notes

- On a 16 GB Apple M4 Mac, `gemma4:12b` was the best-quality tested local coding agent, `qwen3.5:4b` was the best lightweight default, and LM Studio `qwen/qwen3.5-9b` was the best middleweight alternative
- Reasoning/thinking off is the recommended agent mode because otherwise some providers can consume the output budget in hidden reasoning and return a blank visible reply
- Adaptive context mode (`0`) is the recommended default; use a positive fixed context only when the selected model and available memory justify it

## [0.5.0] - 2026-12-22

### Added

- Native iOS/iPadOS companion app using SwiftUI and WebKit
- Configurable backend URL, health/status display, reload, and Stop Server controls on iOS
- Generated iOS app icon and simulator build/run scripts
- XcodeGen project specification plus a committed generated Xcode project
- Continuous-integration build verification for the iOS Simulator app

## [0.4.0] - 2026-12-20

### Removed

- Local password setup, login, sessions, and authentication-protected endpoints
- Web UI logout control, because there is no longer a session to end

### Changed

- The native app control formerly labeled **Log out & Quit** is now **Stop & Quit**
- Runtime state remains outside the packaged app bundle, but no password hash is created or required

## [0.3.0] - 2026-12-20

### Added

- Native Swift/AppKit/WebKit macOS window app
- Native backend lifecycle management and **Log out & Quit** control
- First-run local password setup using salted PBKDF2-SHA256 hashes
- In-memory authenticated sessions with `HttpOnly`, `SameSite=Strict` cookies
- Web UI login and logout controls
- Per-conversation capability controls and presets
- File editing, copying, moving, glob file finding, and regex file searching tools
- Web search, file downloading, and browser-opening tools
- Foreground and background shell command execution tools
- Process listing, process signaling, and system-status tools
- Runtime state storage outside packaged app bundles

### Changed

- Sensitive API endpoints now require authentication
- Packaged runtime state and password hashes are stored under Application Support
- The macOS executable is now a compiled native binary rather than a Terminal-only launcher

## [0.2.0] - 2026-12-19

### Added

- Stop-server button in the web interface
- Backend shutdown endpoint
- macOS install script for `/Applications` or `~/Applications`
- Makefile install targets

## [0.1.0] - 2026-12-19

### Added

- Initial local chat agent for LM Studio and Ollama
- File, folder, URL-fetch, and website-crawl tools
- Markdown rendering for chat messages and `.md` file previews
- Provider scanner for LM Studio, Ollama, and the Hugging Face GGUF cache
- Tool-use-ready model filtering
- Model load settings and advisory resource warnings
- Hugging Face GGUF import into LM Studio
- In-app README with navigation between chat and settings
- GPL-3.0-or-later open-source licensing
- macOS `.app` launcher and `.dmg` build scripts
- Standard-library unittest suite
