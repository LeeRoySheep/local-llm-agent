# Local LLM Agent

**A free, open-source, local-first agent app for tool-ready local models.**

[![verify](https://github.com/LeeRoySheep/local-llm-agent/actions/workflows/verify.yml/badge.svg)](https://github.com/LeeRoySheep/local-llm-agent/actions/workflows/verify.yml)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

**Repository:** <https://github.com/LeeRoySheep/local-llm-agent>

Local LLM Agent connects a native macOS window, an iOS companion shell, and a browser-based chat interface to models running in LM Studio or Ollama. It can scan local model providers, switch models, adjust load settings, render Markdown, import compatible Hugging Face GGUF files into LM Studio, and give the model powerful local tools.

The project contains **no advertisements, analytics, tracking, paid unlocks, or remote service dependency**.

## License

Local LLM Agent is free and open-source software under the **GNU General Public License v3.0 or later**.

See [LICENSE](LICENSE). The GPL was chosen because it keeps the application and published derivatives open source. The upstream project policy is no ads and no tracking; like any OSI-approved license, the GPL cannot prevent an independent fork from changing that policy.

## Important safety note

This application was created for **local edge-case and security testing** and can be expanded to maximum local control. When shell and system capabilities are enabled, the model can run commands and signal processes with the operating-system permissions of the user running the app.

The app intentionally has:

- no login or account system
- no per-action confirmation flow
- no filesystem path sandbox
- no command sandbox
- no network allowlist

The maximum-capability mode is dangerous if pointed at important files, production systems, or untrusted prompts. Keep the server bound to `127.0.0.1` and use the capability presets to reduce power when maximum control is not needed.

The configurable workspace is the default starting folder for relative file paths and shell commands. It is an organization default, not a sandbox: absolute paths and explicit working directories remain available when capabilities are enabled.

## Features

- Native macOS window app using Swift, AppKit, and WebKit
- Native iOS/iPadOS companion app using SwiftUI and WebKit
- Embedded local Python backend; no external runtime dependency beyond Python 3
- No password, login, account, or session requirement
- Native **Stop & Quit** control that stops the backend
- Web UI **Stop server** button
- Local web chat at `http://127.0.0.1:8765`
- Markdown rendering in assistant messages and `.md` file previews
- LM Studio model scanning through the REST API
- Ollama model scanning and startup helper
- Hugging Face GGUF cache detection
- Optional GGUF import into LM Studio using hard links where possible
- Only models advertising tool/function-calling support are selectable
- Model loading and switching from the web interface
- Advisory resource warnings for memory pressure and oversized settings
- Per-conversation agent capability controls and presets
- Configurable agent workspace for new projects and relative tool paths
- Guided first-run tour covering model setup, workspace, capabilities, chat, and shutdown
- Opt-in local debug workflow log with trace IDs, timestamps, prompts, model responses, tool calls, results, and errors
- Deterministic Xcode environment preflight for iOS/macOS/Xcode coding requests
- About/help tab with repository link, GPL notice, and PayPal donation link
- Python standard-library-only backend runtime

## Agent tools

Tools are grouped so they can be enabled or disabled in **Settings / models → Agent capabilities**. Changes apply immediately to the current conversation and are used for subsequent messages.

| Group | Tools |
|---|---|
| Files and folders | `list_folder`, `read_file`, `write_file`, `edit_file`, `copy_path`, `move_path`, `create_folder`, `find_files`, `search_files` |
| Web | `fetch_url`, `download_file`, `crawl_website`, `web_search`, `open_in_browser` |
| Shell commands | `run_shell_command`, `start_background_command`, `check_background_command` |
| System and processes | `list_processes`, `stop_process`, `get_system_status` |

Capability presets:

- **Files + web** — original low-power file/folder and web-crawling mode
- **Coding** — files, web, and shell commands; no process-control tools
- **Maximum local control** — all file, web, shell, system, and process tools

`run_shell_command` executes through the local shell and returns stdout, stderr, exit code, and timeout status. `stop_process` can send `TERM`, `KILL`, `INT`, or `HUP` to a selected PID. Relative file paths, downloads, and shell working directories default to the configured agent workspace; absolute paths and explicit working directories remain available. Treat enabled tools as equivalent to giving the model direct access to your user account.

## Debug workflow log and guided tour

The first launch opens a guided tour covering provider scanning, tool-ready model selection, workspace setup, capabilities, chat, and shutdown. Reopen it any time from **Help / About → Start guided tour**.

The optional debug workflow log records a local JSONL trace for each chat workflow:

- UTC timestamp, sequence number, trace ID, provider, model, and workspace
- user prompt and current system prompt
- complete model request snapshots for each round
- assistant responses, separate provider thinking output when present, and normalized tool calls
- provider metadata such as finish/done reason and token or duration counters when supplied
- tool arguments and complete tool results
- final replies, tool-round exhaustion, rejections, and errors

Enable it in **Help / About → Debug workflow log**. The file is stored locally as `.agent_workflow.jsonl` in the runtime directory and is ignored by git. Disable it when finished and clear it before sharing logs because prompts, file contents, command output, or paths may contain sensitive local data.

The About tab also links to the public repository, GPL license policy, and an optional PayPal donation page. Donations are optional and unlock nothing.

## Requirements

- macOS
- Python 3.10 or newer
- LM Studio with its local server enabled
- An LM Studio API token
- Xcode or Xcode Command Line Tools for building the native macOS app (`swiftc`)
- Full Xcode with the iOS Simulator SDK for building the iOS companion app
- Optional: Ollama
- Optional: GGUF files in the Hugging Face cache

No Python packages need to be installed.

## Download a release

Release artifacts are published on the [GitHub Releases page](https://github.com/LeeRoySheep/local-llm-agent/releases).

For macOS, download both the DMG and its `.sha256` file into the same folder, verify the checksum, then open the DMG and drag **Local LLM Agent** into Applications:

```bash
shasum -a 256 -c LocalLLMAgent-<version>.dmg.sha256
```

The macOS app is unsigned and unnotarized. If Gatekeeper blocks a downloaded copy, right-click the app and choose **Open**.

The iOS artifact is a Simulator build, not an App Store or physical-device build. On a Mac with Xcode and a booted iOS Simulator, verify it and install it with:

```bash
shasum -a 256 -c LocalLLMAgent-iOS-Simulator-<version>.zip.sha256
unzip LocalLLMAgent-iOS-Simulator-<version>.zip
xcrun simctl install booted "Local LLM Agent iOS.app"
xcrun simctl launch booted dev.localllmagent.mobile
```

The iOS companion still requires the Mac backend. By default that backend stays bound to `127.0.0.1`, which is suitable for the Simulator on the same Mac.

## Quick start from source

```bash
git clone https://github.com/LeeRoySheep/local-llm-agent.git
cd local-llm-agent
cp .env.example .env
```

Edit `.env` and replace `paste-your-token-here` with your LM Studio API token. Then run:

```bash
python3 app.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Then open **Settings / models**, press **Update model list**, choose a tool-ready model, and press **Load / apply**.

## Run as a native macOS app

Build the native app bundle:

```bash
./scripts/build_mac_app.sh
```

Then open:

```text
dist/Local LLM Agent.app
```

The app starts the bundled Python backend as a child process, waits for it, and displays the local web interface inside a native WebKit window. Its top bar includes:

- **Reload**
- **Open in Browser**
- **Stop & Quit**

**Stop & Quit** requests server shutdown and exits the app. When the app owns the backend process, closing the window also terminates that backend child process.

To build a distributable disk image:

```bash
./scripts/build_dmg.sh
```

This creates:

```text
dist/LocalLLMAgent-<version>.dmg
dist/LocalLLMAgent-<version>.dmg.sha256
```

The app is unsigned and unnotarized, which is normal for a locally built open-source project. Locally built copies normally open directly; downloaded unsigned copies may require right-click → **Open** depending on the recipient's Gatekeeper settings.

## Build the iOS companion app

The first iOS phase is a native SwiftUI/WebKit companion shell. It checks `/health`, shows the active model and tool count, and loads the existing local agent web UI in a `WKWebView`.

Build for the iOS Simulator:

```bash
./scripts/build_ios_app.sh
```

This creates:

```text
dist/Local LLM Agent iOS.app
```

Build the release-style Simulator zip and checksum:

```bash
./scripts/package_ios_simulator.sh
```

This creates:

```text
dist/LocalLLMAgent-iOS-Simulator-<version>.zip
dist/LocalLLMAgent-iOS-Simulator-<version>.zip.sha256
```

Build and launch it in the default iPad Pro 11-inch simulator:

```bash
./scripts/run_ios_simulator.sh
```

Choose a different available simulator with:

```bash
IOS_SIMULATOR="iPhone 18 Pro" ./scripts/run_ios_simulator.sh
```

In the Simulator, the default backend URL is:

```text
http://127.0.0.1:8765
```

That reaches the backend running on the host Mac.

For a physical iPad or iPhone, the iOS app must use the Mac's LAN address, for example `http://192.168.1.20:8765`. Set `AGENT_HOST=0.0.0.0` in the backend `.env` only on a trusted network, restart the backend, and then enter the Mac URL in the iOS app. This exposes the no-login agent API to that network, so do not use it on public or untrusted networks.

The iOS project lives in `ios/` and can be regenerated from `ios/project.yml` with XcodeGen. The generated Xcode project is also committed so XcodeGen is not required for normal builds. Standalone on-device model inference and mobile-native tools are planned later; the current iOS phase intentionally uses the desktop backend.

## Install into Applications

Install for all users of this Mac so the icon appears in Launchpad and Spotlight:

```bash
./scripts/install_mac_app.sh --system
```

or:

```bash
make install-system
```

Install only for the current user:

```bash
./scripts/install_mac_app.sh --user
```

When updating an already installed copy, add `--replace`:

```bash
./scripts/install_mac_app.sh --system --replace
```

The app bundle does **not** contain your private `.env`, API token, or runtime state. On first launch it creates its runtime directory:

```text
~/Library/Application Support/LocalLLMAgent/
```

Important files there include:

```text
.env                    non-bundled local configuration
.agent_state.json       selected provider/model/settings/capabilities/workspace/debug flag
.agent_workflow.jsonl   optional local debug workflow trace; ignored by git
workspace/              default folder for relative agent file and shell work
```

The backend log is written to:

```text
~/Library/Logs/LocalLLMAgent.log
```

## Configuration

Configuration is read in this order; earlier values win:

1. `AGENT_ENV_FILE`, when set
2. `.env` beside `app.py`
3. `~/Library/Application Support/LocalLLMAgent/.env`

Common settings:

```text
LM_API_TOKEN=paste-your-token-here
LM_STUDIO_URL=http://127.0.0.1:1234/v1
OLLAMA_URL=http://127.0.0.1:11434
AGENT_HOST=127.0.0.1
AGENT_PORT=8765
CONTEXT_LENGTH=0
MAX_TOKENS=2048
TEMPERATURE=0.2
```

Packaged launches also set `AGENT_STATE_DIR` so runtime state stays in the user's Application Support directory instead of inside the app bundle. The default workspace is `workspace/` inside that runtime directory; source runs therefore use `./workspace/` and packaged app runs use `~/Library/Application Support/LocalLLMAgent/workspace/`. Change it in **Settings / models → Agent workspace** or set an initial `AGENT_WORKSPACE` value in `.env`.

## Shutdown controls

There is no login or session layer. Shutdown controls have these effects:

| Control | Effect |
|---|---|
| Web UI **Stop server** | Stops the backend server |
| Native app **Stop & Quit** | Requests backend shutdown and closes the app |
| Native window close | Stops the bundled backend child process when the app started it |

## Using the interface

| Location | Link or button | Result |
|---|---|---|
| Chat header | **README** | Opens the rendered in-app guide |
| Chat header | **Settings / models** | Opens capabilities, provider scanning, model selection, and load settings |
| Chat header | **Reset chat** | Clears the current conversation |
| Chat header | **Stop server** | Stops the local agent server |
| Settings dialog | **← Back to chat** | Returns to the chat |
| Settings dialog | **Open README** | Switches from settings to the guide |
| README dialog | **← Back to chat** | Returns to the chat |
| README dialog | **Open settings / models** | Switches from the guide to model settings |

Use **Settings / models → Update model list** to rescan providers. Select a tool-ready model, adjust the load settings, then press **Load / apply**.

Changing a model resets the chat history so tool-calling state from one model/provider is not sent to another.

## Model providers

| Provider | What is scanned | Selectable? |
|---|---|---|
| LM Studio | Local models reported by the LM Studio REST API | Yes, when marked tool-use-ready |
| Ollama | Installed models reported by the Ollama API | Yes, when the `tools` capability is present |
| Hugging Face cache | Cached `.gguf` files under `~/.cache/huggingface/hub` | Not directly; import into LM Studio first |

Provider references:

- [LM Studio documentation](https://lmstudio.ai/docs)
- [Ollama](https://ollama.com/)
- [Hugging Face](https://huggingface.co/)

## Load settings

| Setting | Meaning |
|---|---|
| Context tokens | Context/window size requested when loading the model; `0` means adaptive by model size |
| Max output tokens | Maximum tokens generated for one response |
| Temperature | Generation randomness |
| Parallel predictions | LM Studio concurrent prediction slots |
| Eval batch size | LM Studio prompt evaluation batch size |
| MoE experts | Optional expert count for supported MoE models; `0` means automatic |
| Ollama keep alive | How long Ollama keeps the model in memory |
| Reasoning / thinking | Controls provider reasoning output; Off is the default for agent use because some models otherwise leave the visible answer empty |
| Flash attention | LM Studio flash-attention option |
| KV cache on GPU | Whether LM Studio keeps the KV cache on GPU |
| Unload other loaded models | Frees memory before loading the selected model |

Adaptive context uses larger windows for small models and smaller windows for memory-heavy models: up to 2.5 GiB → 65536 tokens, up to 5 GiB → 32768, up to 8.5 GiB → 16384, and larger models → 8192, capped by the advertised model maximum. Enter a positive value to override it manually. For difficult multi-file programming on a 16 GB machine, 32768 is a practical manual upper-middle setting for small models; 16384 is safer for 9B/12B-class models.

Resource warnings are intentionally **advisory, not walls**. Even a red danger warning does not prevent loading.

## Development

Run the test suite:

```bash
python3 -m unittest discover -s tests -v
```

Check syntax:

```bash
python3 -m py_compile app.py
node --check static/app.js
bash -n scripts/build_mac_app.sh
bash -n scripts/build_dmg.sh
bash -n scripts/install_mac_app.sh
bash -n scripts/build_ios_app.sh
bash -n scripts/package_ios_simulator.sh
bash -n scripts/run_ios_simulator.sh
```

Build-test the native Swift executable without making a full bundle:

```bash
swiftc -O -o /tmp/local-llm-agent-test macos/main.swift
```

Build the iOS Simulator app:

```bash
make ios
```

Build the zipped iOS Simulator artifact and checksum:

```bash
make ios-zip
```

Project layout:

```text
app.py                 stdlib-only local server, agent loop, and tools
static/                browser interface used by the native apps
macos/main.swift       native AppKit/WebKit window and backend lifecycle
ios/                   native SwiftUI/WebKit iOS companion app
scripts/               platform build, DMG, icon, install, and simulator scripts
tests/                 stdlib unittest suite
workspace/             generated default workspace for source runs; ignored by git
.env.example           non-secret configuration template
VERSION                project version used by macOS build scripts
LICENSE                GPL-3.0 license text
CHANGELOG.md           release history
CONTRIBUTING.md        contributor instructions
SECURITY.md            security posture and reporting notes
```

## Contributing

Contributions are welcome under GPL-3.0-or-later. See [CONTRIBUTING.md](CONTRIBUTING.md).
