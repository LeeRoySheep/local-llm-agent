# Local LLM Agent

**A free, open-source, local-first macOS chat agent for tool-ready local models.**

Local LLM Agent connects a browser-based chat interface to models running in LM Studio or Ollama. It can scan local model providers, switch models, adjust load settings, render Markdown, import compatible Hugging Face GGUF files into LM Studio, and give the model file/folder/web tools.

The project contains **no advertisements, analytics, tracking, account system, paid unlocks, or remote service dependency**.

## License

Local LLM Agent is free and open-source software under the **GNU General Public License v3.0 or later**.

See [LICENSE](LICENSE). The GPL was chosen because it keeps the application and published derivatives open source. The upstream project policy is no ads and no tracking; like any OSI-approved license, the GPL cannot prevent an independent fork from changing that policy.

## Important safety note

This application was created for **local edge-case and security testing**. It intentionally has:

- no shell tool
- no app login
- no per-action confirmation flow
- no path sandbox

The model can use only these tools:

- `list_folder`
- `read_file`
- `write_file`
- `create_folder`
- `fetch_url`
- `crawl_website`

File operations run with the operating-system permissions of the user running the app. Keep the server bound to `127.0.0.1` and use it only with local models and folders you intend to test.

## Features

- Local web chat at `http://127.0.0.1:8765`
- Markdown rendering in assistant messages and `.md` file previews
- LM Studio model scanning through the REST API
- Ollama model scanning and startup helper
- Hugging Face GGUF cache detection
- Optional GGUF import into LM Studio using hard links where possible
- Only models advertising tool/function-calling support are selectable
- Model loading and switching from the web interface
- Advisory resource warnings for memory pressure and oversized settings
- macOS `.app` launcher build script
- Install script for `/Applications` or `~/Applications`
- Stop-server button in the web interface
- Python standard-library-only runtime

## Requirements

- macOS
- Python 3.10 or newer
- LM Studio with its local server enabled
- An LM Studio API token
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

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). On first run, open **Settings / models**, press **Update model list**, choose a tool-ready model, and press **Load / apply**.

## Run as a macOS app

Build the launcher bundle:

```bash
./scripts/build_mac_app.sh
```

Then open:

```text
dist/Local LLM Agent.app
```

To build a distributable disk image:

```bash
./scripts/build_dmg.sh
```

This creates:

```text
dist/LocalLLMAgent-<version>.dmg
```

The app launcher opens a Terminal window running the local server and then opens the chat in your default browser. Keep the Terminal window open while using the agent. Press `Ctrl+C` in that window or close the window to stop the server.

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

The app bundle does **not** contain your private `.env` or API token. On first launch it creates:

```text
~/Library/Application Support/LocalLLMAgent/.env
```

Edit that file and paste your LM Studio token there, or set `AGENT_ENV_FILE` to another environment file.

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

Runtime provider/model selections are stored in `.agent_state.json`.

## Using the interface

| Location | Link or button | Result |
|---|---|---|
| Chat header | **README** | Opens the rendered in-app guide |
| Chat header | **Settings / models** | Opens provider scanning, model selection, and load settings |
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
```

Project layout:

```text
app.py                 stdlib-only local server and agent loop
static/                browser interface
scripts/               macOS app build script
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
