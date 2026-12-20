# Local LLM Agent

**A free, open-source, local-first macOS agent app for tool-ready local models.**

Local LLM Agent connects a native macOS window and browser-based chat interface to models running in LM Studio or Ollama. It can scan local model providers, switch models, adjust load settings, render Markdown, import compatible Hugging Face GGUF files into LM Studio, and give the model powerful local tools.

The project contains **no advertisements, analytics, tracking, paid unlocks, or remote service dependency**.

## License

Local LLM Agent is free and open-source software under the **GNU General Public License v3.0 or later**.

See [LICENSE](LICENSE). The GPL was chosen because it keeps the application and published derivatives open source. The upstream project policy is no ads and no tracking; like any OSI-approved license, the GPL cannot prevent an independent fork from changing that policy.

## Important safety note

This application was created for **local edge-case and security testing** and can be expanded to maximum local control. When shell and system capabilities are enabled, the model can run commands and signal processes with the operating-system permissions of the user running the app.

The app now has a local password login because it controls powerful tools. It still intentionally has:

- no per-action confirmation flow
- no filesystem path sandbox
- no command sandbox
- no network allowlist

The maximum-capability mode is dangerous if pointed at important files, production systems, or untrusted prompts. Keep the server bound to `127.0.0.1`, use a strong local password, and use the capability presets to reduce power when maximum control is not needed.

## Features

- Native macOS window app using Swift, AppKit, and WebKit
- Embedded local Python backend; no external runtime dependency beyond Python 3
- Local password setup, login, and logout
- Native **Log out & Quit** control that stops the backend
- Web UI **Log out** button and separate **Stop server** button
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

`run_shell_command` executes through the local shell and returns stdout, stderr, exit code, and timeout status. `stop_process` can send `TERM`, `KILL`, `INT`, or `HUP` to a selected PID. Treat both as equivalent to giving the model direct access to your user account.

## Requirements

- macOS
- Python 3.10 or newer
- LM Studio with its local server enabled
- An LM Studio API token
- Xcode or Xcode Command Line Tools for building the native macOS app (`swiftc`)
- Optional: Ollama
- Optional: GGUF files in the Hugging Face cache

No Python packages need to be installed.

## Quick start from source

```bash
cd /Users/leeroystevenson/PycharmProjects/lmstudio-agent
cp .env.example .env
```

Edit `.env` and replace `paste-your-token-here` with your LM Studio API token. Then run:

```bash
python3 app.py
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). On first run, create the local password. Then open **Settings / models**, press **Update model list**, choose a tool-ready model, and press **Load / apply**.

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
- **Log out & Quit**

**Log out & Quit** requests server shutdown and exits the app. When the app owns the backend process, closing the window also terminates that backend child process.

To build a distributable disk image:

```bash
./scripts/build_dmg.sh
```

This creates:

```text
dist/LocalLLMAgent-<version>.dmg
```

The app is unsigned and unnotarized, which is normal for a locally built open-source project. Locally built copies normally open directly; downloaded unsigned copies may require right-click → **Open** depending on the recipient's Gatekeeper settings.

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

The app bundle does **not** contain your private `.env`, API token, password hash, or runtime state. On first launch it creates its runtime directory:

```text
~/Library/Application Support/LocalLLMAgent/
```

Important files there include:

```text
.env                 non-bundled local configuration
.agent_state.json    selected provider/model/settings/capabilities
.agent_auth.json     salted PBKDF2 local password hash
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
MAX_TOKENS=2048
TEMPERATURE=0.2
```

Packaged launches also set `AGENT_STATE_DIR` so state and authentication data stay in the user's Application Support directory instead of inside the app bundle.

## Authentication and shutdown

The first time the server runs, it asks you to create a local password. The password is stored only as a salted PBKDF2-SHA256 hash in `.agent_auth.json`; the plain password is not stored.

After login, the browser receives an `HttpOnly`, `SameSite=Strict` session cookie. Sessions are held in memory and disappear when the server stops.

Buttons have distinct effects:

| Control | Effect |
|---|---|
| Web UI **Log out** | Ends the browser session but leaves the server running |
| Web UI **Stop server** | Stops the backend; all sessions disappear |
| Native app **Log out & Quit** | Requests backend shutdown and closes the app |
| Native window close | Stops the bundled backend child process when the app started it |

## Using the interface

| Location | Link or button | Result |
|---|---|---|
| Chat header | **README** | Opens the rendered in-app guide |
| Chat header | **Settings / models** | Opens capabilities, provider scanning, model selection, and load settings |
| Chat header | **Reset chat** | Clears the current conversation |
| Chat header | **Log out** | Ends the current browser session |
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
| Context tokens | Context/window size requested when loading the model |
| Max output tokens | Maximum tokens generated for one response |
| Temperature | Generation randomness |
| Parallel predictions | LM Studio concurrent prediction slots |
| Eval batch size | LM Studio prompt evaluation batch size |
| MoE experts | Optional expert count for supported MoE models; `0` means automatic |
| Ollama keep alive | How long Ollama keeps the model in memory |
| Flash attention | LM Studio flash-attention option |
| KV cache on GPU | Whether LM Studio keeps the KV cache on GPU |
| Unload other loaded models | Frees memory before loading the selected model |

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
```

Build-test the native Swift executable without making a full bundle:

```bash
swiftc -O -o /tmp/local-llm-agent-test macos/main.swift
```

Project layout:

```text
app.py                 stdlib-only local server, auth, agent loop, and tools
static/                browser interface used by the native app
macos/main.swift       native AppKit/WebKit window and backend lifecycle
scripts/               macOS app, DMG, icon, and install scripts
tests/                 stdlib unittest suite
.env.example           non-secret configuration template
VERSION                project version used by macOS build scripts
LICENSE                GPL-3.0 license text
CHANGELOG.md           release history
CONTRIBUTING.md        contributor instructions
SECURITY.md            security posture and reporting notes
```

## Contributing

Contributions are welcome under GPL-3.0-or-later. See [CONTRIBUTING.md](CONTRIBUTING.md).
