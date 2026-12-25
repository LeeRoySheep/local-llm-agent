#!/usr/bin/env python3
# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Local LLM agent with configurable file, web, shell, and system tools.

Run with: python3 app.py
Open:     http://127.0.0.1:8765
"""

import copy
import json
import os
import platform
import re
import secrets
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
runtime_dir_raw = os.getenv("AGENT_STATE_DIR")
RUNTIME_DIR = Path(os.path.expandvars(os.path.expanduser(runtime_dir_raw))).resolve() if runtime_dir_raw else BASE_DIR
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
STATE_PATH = RUNTIME_DIR / ".agent_state.json"
DEBUG_LOG_PATH = RUNTIME_DIR / ".agent_workflow.jsonl"


def load_dotenv(path):
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_environment():
    explicit_env = os.getenv("AGENT_ENV_FILE")
    if explicit_env:
        load_dotenv(Path(os.path.expandvars(os.path.expanduser(explicit_env))))
    load_dotenv(BASE_DIR / ".env")
    load_dotenv(Path.home() / "Library" / "Application Support" / "LocalLLMAgent" / ".env")


load_environment()

workspace_env = Path(os.path.expandvars(os.path.expanduser(os.getenv("AGENT_WORKSPACE", "workspace"))))
DEFAULT_WORKSPACE = (workspace_env if workspace_env.is_absolute() else RUNTIME_DIR / workspace_env).resolve()

LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://127.0.0.1:1234/v1").rstrip("/")
LM_API_TOKEN = os.getenv("LM_API_TOKEN") or os.getenv("LM_STUDIO_API_KEY") or ""
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
AGENT_HOST = os.getenv("AGENT_HOST", "127.0.0.1")
AGENT_PORT = int(os.getenv("AGENT_PORT", "8765"))
MAX_TOOL_ROUNDS = int(os.getenv("MAX_TOOL_ROUNDS", "10"))
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "30"))
LM_TIMEOUT = int(os.getenv("LM_TIMEOUT", "300"))

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a local coding and testing agent running through a local LLM. "
    "You help the user inspect and modify files and folders, edit and test code, research web content, "
    "run local commands, and inspect local processes using the enabled capabilities. "
    "Use the available tools whenever information or changes are needed instead of guessing. "
    "For coding tasks, inspect relevant files before editing them, make the requested change, "
    "then verify by reading back or testing what changed when practical. When asked to check, use, "
    "install, or build with local tools such as Xcode, verify the real environment with the available "
    "tools before giving instructions; report command output instead of claiming a tool is missing. "
    "If an attempt fails, diagnose the exact error and try a different concrete step instead of "
    "repeating the same instructions. If a file or command result is truncated, never guess the missing content; "
    "use search, a narrower command, or a larger read limit before answering. Prefer precise non-destructive "
    "inspection before broad changes. When the user asks for a new standalone project, create it in a "
    "dedicated new subdirectory; do not overwrite repository handoff, roadmap, license, or unrelated "
    "documentation unless explicitly asked. Never claim a tool action happened unless the tool result confirms it. "
    "Keep final answers concise and mention important paths or URLs. "
    "Use Markdown formatting when it makes answers easier to read.",
)

LEGACY_DEFAULT_CONTEXT_LENGTH = 65536
AUTO_CONTEXT_LENGTH = 0

DEFAULT_SETTINGS = {
    "context_length": int(os.getenv("CONTEXT_LENGTH", str(AUTO_CONTEXT_LENGTH))),
    "max_tokens": int(os.getenv("MAX_TOKENS", "2048")),
    "temperature": float(os.getenv("TEMPERATURE", "0.2")),
    "parallel": 1,
    "eval_batch_size": 512,
    "flash_attention": True,
    "offload_kv_cache_to_gpu": True,
    "num_experts": 0,
    "unload_others": True,
    "keep_alive_minutes": 30,
    "think": False,
}


def default_active_config():
    return {
        "provider": "lmstudio",
        "model": os.getenv("LM_MODEL", ""),
        "settings": copy.deepcopy(DEFAULT_SETTINGS),
        "agent_capabilities": {"files": True, "web": True, "shell": True, "system": True},
        "workspace": str(DEFAULT_WORKSPACE),
        "debug_logging": False,
    }


def clean_workspace(path):
    raw = str(path or "").strip()
    if not raw:
        return DEFAULT_WORKSPACE
    candidate = Path(os.path.expandvars(os.path.expanduser(raw)))
    if not candidate.is_absolute():
        candidate = RUNTIME_DIR / candidate
    return candidate.resolve()


def workspace_path():
    path = clean_workspace(get_active_config().get("workspace"))
    if path.exists() and not path.is_dir():
        raise ValueError(f"Agent workspace is not a folder: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_active_config():
    config = default_active_config()
    if STATE_PATH.exists():
        try:
            saved = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                if saved.get("provider"):
                    config["provider"] = saved["provider"]
                if saved.get("model"):
                    config["model"] = saved["model"]
                if isinstance(saved.get("settings"), dict):
                    config["settings"].update(saved["settings"])
                    if config["settings"].get("context_length") == LEGACY_DEFAULT_CONTEXT_LENGTH:
                        config["settings"]["context_length"] = DEFAULT_SETTINGS["context_length"]
                if isinstance(saved.get("agent_capabilities"), dict):
                    for group, enabled in saved["agent_capabilities"].items():
                        if group in config["agent_capabilities"]:
                            config["agent_capabilities"][group] = bool(enabled)
                if saved.get("workspace"):
                    config["workspace"] = str(clean_workspace(saved["workspace"]))
                if "debug_logging" in saved:
                    config["debug_logging"] = bool(saved.get("debug_logging"))
        except Exception:
            pass
    return config


active_lock = threading.Lock()
active_config = load_active_config()


def get_active_config():
    with active_lock:
        return copy.deepcopy(active_config)


def set_active_config(provider, model, settings):
    global active_config
    with active_lock:
        previous_capabilities = active_config.get("agent_capabilities") or {}
        previous_workspace = active_config.get("workspace") or str(DEFAULT_WORKSPACE)
        previous_debug_logging = bool(active_config.get("debug_logging"))
        active_config = {
            "provider": provider,
            "model": model,
            "settings": copy.deepcopy(settings),
            "agent_capabilities": copy.deepcopy(previous_capabilities),
            "workspace": previous_workspace,
            "debug_logging": previous_debug_logging,
        }
        STATE_PATH.write_text(json.dumps(active_config, indent=2), encoding="utf-8")
        return copy.deepcopy(active_config)


def set_workspace(path):
    global active_config
    folder = clean_workspace(path)
    if folder.exists() and not folder.is_dir():
        raise ValueError(f"Agent workspace is not a folder: {folder}")
    folder.mkdir(parents=True, exist_ok=True)
    with active_lock:
        active_config["workspace"] = str(folder)
        STATE_PATH.write_text(json.dumps(active_config, indent=2), encoding="utf-8")
        return copy.deepcopy(active_config)


def workspace_payload():
    config = get_active_config()
    folder = workspace_path()
    return {
        "path": str(folder),
        "default": str(DEFAULT_WORKSPACE),
        "source_root": str(BASE_DIR),
        "active": config,
    }


workflow_log_lock = threading.Lock()
workflow_sequence = 0


def utc_stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def new_trace_id():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)


def record_workflow_event(event, data=None, trace_id=None, force=False):
    global workflow_sequence
    try:
        active = get_active_config()
        if not force and not active.get("debug_logging"):
            return None
        with workflow_log_lock:
            if workflow_sequence == 0 and DEBUG_LOG_PATH.exists():
                workflow_sequence = sum(1 for _ in DEBUG_LOG_PATH.open("r", encoding="utf-8", errors="replace"))
            workflow_sequence += 1
            entry = {
                "timestamp": utc_stamp(),
                "sequence": workflow_sequence,
                "trace_id": trace_id or new_trace_id(),
                "event": event,
                "provider": active.get("provider"),
                "model": active.get("model"),
                "workspace": active.get("workspace"),
                "data": data or {},
            }
            DEBUG_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with DEBUG_LOG_PATH.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
            return entry
    except Exception:
        return None


def set_debug_logging(enabled):
    global active_config
    enabled = bool(enabled)
    with active_lock:
        active_config["debug_logging"] = enabled
        STATE_PATH.write_text(json.dumps(active_config, indent=2), encoding="utf-8")
    record_workflow_event("debug_logging_enabled" if enabled else "debug_logging_disabled", force=True)
    return debug_payload()


def read_debug_entries(limit=200):
    if not DEBUG_LOG_PATH.exists():
        return []
    entries = []
    for line in DEBUG_LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            entries.append({"event": "unparsed_log_line", "data": {"line": line}})
    return entries[-max(1, int(limit or 200)):]


def debug_payload(limit=200):
    entries = read_debug_entries(limit=limit)
    return {
        "enabled": bool(get_active_config().get("debug_logging")),
        "path": str(DEBUG_LOG_PATH),
        "entries": entries,
        "entry_count": len(read_debug_entries(limit=100000)),
        "size_bytes": DEBUG_LOG_PATH.stat().st_size if DEBUG_LOG_PATH.exists() else 0,
    }


def clear_debug_log():
    if DEBUG_LOG_PATH.exists():
        DEBUG_LOG_PATH.unlink()
    record_workflow_event("debug_log_cleared", force=True)
    return debug_payload()


def set_agent_capabilities(capabilities):
    global active_config
    with active_lock:
        current = active_config.setdefault("agent_capabilities", {})
        for group in TOOL_GROUPS:
            if group in capabilities:
                current[group] = bool(capabilities[group])
        STATE_PATH.write_text(json.dumps(active_config, indent=2), encoding="utf-8")
        return copy.deepcopy(active_config)


def token_is_missing():
    return not LM_API_TOKEN or LM_API_TOKEN.strip().lower() in {"", "paste-your-token-here", "your-token-here"}


def lmstudio_root():
    root = LM_STUDIO_URL.rstrip("/")
    if root.endswith("/v1"):
        root = root[:-3]
    return root.rstrip("/")


def http_json(method, url, payload=None, headers=None, timeout=10):
    body = None
    request_headers = {}
    if headers:
        request_headers.update(headers)
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        request_headers.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
            if not raw.strip():
                return {}
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:2000]
        raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach {url}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON from {url}: {exc}") from exc


def lmstudio_api(path, method="GET", payload=None, timeout=10):
    headers = {}
    if LM_API_TOKEN:
        headers["Authorization"] = f"Bearer {LM_API_TOKEN}"
    return http_json(method, lmstudio_root() + path, payload=payload, headers=headers, timeout=timeout)


def ollama_api(path, method="GET", payload=None, timeout=10):
    return http_json(method, OLLAMA_URL + path, payload=payload, timeout=timeout)


def system_memory_info():
    total = None
    free_percent = None
    try:
        if os.path.exists("/proc/meminfo"):
            values = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    values[parts[0].rstrip(":")] = int(parts[1]) * 1024
            total = values.get("MemTotal")
            available = values.get("MemAvailable")
            if total and available is not None:
                free_percent = round(available * 100 / total)
        elif shutil.which("sysctl"):
            total = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
            try:
                output = subprocess.check_output(["memory_pressure"], text=True, stderr=subprocess.DEVNULL)
                match = re.search(r"System-wide memory free percentage:\s*(\d+)%", output)
                if match:
                    free_percent = int(match.group(1))
            except Exception:
                pass
    except Exception:
        pass
    result = {"memory_total_bytes": total, "memory_free_percent": free_percent}
    if total and free_percent is not None:
        result["memory_available_estimate_bytes"] = int(total * free_percent / 100)
    else:
        result["memory_available_estimate_bytes"] = None
    return result


def format_bytes(value):
    if value is None:
        return "unknown"
    value = float(value)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TB"


def normalized_context_metadata(model):
    model = model or {}
    size = model.get("size_bytes") or model.get("size") or 0
    max_context = model.get("max_context_length") or model.get("context_length") or 0
    try:
        size = int(size)
    except (TypeError, ValueError):
        size = 0
    try:
        max_context = int(max_context)
    except (TypeError, ValueError):
        max_context = 0
    return {"size_bytes": size, "max_context_length": max_context}


def recommended_context_length(model):
    metadata = normalized_context_metadata(model)
    size = metadata["size_bytes"]
    if size <= 0:
        recommended = 16384
    elif size <= int(2.5 * 1024**3):
        recommended = 65536
    elif size <= 5 * 1024**3:
        recommended = 32768
    elif size <= int(8.5 * 1024**3):
        recommended = 16384
    else:
        recommended = 8192
    max_context = metadata["max_context_length"]
    if max_context:
        recommended = min(recommended, max_context)
    return recommended


model_context_cache = {}
model_context_cache_lock = threading.Lock()


def remember_model_context_metadata(provider, model_key, metadata):
    if not provider or not model_key:
        return
    normalized = normalized_context_metadata(metadata)
    with model_context_cache_lock:
        model_context_cache[(provider, model_key)] = normalized


def lookup_model_context_metadata(provider, model_key):
    cache_key = (provider, model_key)
    with model_context_cache_lock:
        cached = model_context_cache.get(cache_key)
    if cached is not None:
        return copy.deepcopy(cached)

    metadata = {}
    try:
        if provider == "ollama":
            tags = ollama_api("/api/tags", timeout=5)
            selected = next((item for item in tags.get("models", []) if (item.get("name") or item.get("model")) == model_key), None)
            show = ollama_api("/api/show", method="POST", payload={"model": model_key}, timeout=8)
            metadata = {
                "size_bytes": (selected or {}).get("size"),
                "max_context_length": ollama_context_length(show),
            }
        elif provider == "lmstudio":
            data = lmstudio_api("/api/v1/models", timeout=8)
            selected = next((item for item in data.get("models", []) if item.get("key") == model_key), None) or {}
            metadata = {
                "size_bytes": selected.get("size_bytes"),
                "max_context_length": selected.get("max_context_length"),
            }
    except Exception:
        metadata = {}
    remember_model_context_metadata(provider, model_key, metadata)
    with model_context_cache_lock:
        return copy.deepcopy(model_context_cache.get(cache_key) or {"size_bytes": 0, "max_context_length": 0})


def context_length_is_auto(value):
    try:
        return int(value or 0) == AUTO_CONTEXT_LENGTH
    except (TypeError, ValueError):
        return False


def resolve_context_length(settings, model=None, provider=None, model_key=None):
    try:
        requested = int(settings.get("context_length") or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("context_length must be an integer") from exc
    if requested < 0:
        raise ValueError("context_length must be zero or a positive integer")
    if requested:
        return requested
    metadata = model if model is not None else lookup_model_context_metadata(provider, model_key)
    return recommended_context_length(metadata)


def scan_lmstudio():
    provider = {
        "id": "lmstudio",
        "name": "LM Studio",
        "installed": Path.home().joinpath(".lmstudio").exists(),
        "running": False,
        "endpoint": LM_STUDIO_URL,
        "models": [],
        "skipped_models": 0,
        "error": None,
    }
    try:
        data = lmstudio_api("/api/v1/models", timeout=8)
        provider["running"] = True
        skipped = 0
        for item in data.get("models", []):
            capabilities = item.get("capabilities") or {}
            tool_ready = item.get("type") == "llm" and capabilities.get("trained_for_tool_use") is True
            if not tool_ready:
                skipped += 1
                continue
            loaded_instances = item.get("loaded_instances") or []
            loaded_config = (loaded_instances[0].get("config") or {}) if loaded_instances else {}
            remember_model_context_metadata("lmstudio", item.get("key"), item)
            provider["models"].append(
                {
                    "provider": "lmstudio",
                    "key": item.get("key"),
                    "name": item.get("display_name") or item.get("key"),
                    "size_bytes": item.get("size_bytes"),
                    "size_label": format_bytes(item.get("size_bytes")),
                    "params": item.get("params_string"),
                    "architecture": item.get("architecture"),
                    "format": item.get("format"),
                    "quantization": (item.get("quantization") or {}).get("name"),
                    "max_context_length": item.get("max_context_length"),
                    "recommended_context_length": recommended_context_length(item),
                    "tool_ready": True,
                    "loaded": bool(loaded_instances),
                    "loaded_instances": loaded_instances,
                    "loaded_context_length": loaded_config.get("context_length"),
                    "loaded_parallel": loaded_config.get("parallel"),
                    "vision": capabilities.get("vision"),
                    "reasoning": capabilities.get("reasoning"),
                }
            )
        provider["skipped_models"] = skipped
    except Exception as exc:
        provider["error"] = str(exc)
    return provider


def ollama_installed():
    return bool(shutil.which("ollama")) or Path.home().joinpath(".ollama").exists()


def ollama_context_length(show_data):
    info = show_data.get("model_info") or {}
    for key, value in info.items():
        if key.endswith(".context_length") or key == "context_length":
            try:
                return int(value)
            except Exception:
                pass
    return None


def scan_ollama():
    provider = {
        "id": "ollama",
        "name": "Ollama",
        "installed": ollama_installed(),
        "running": False,
        "endpoint": OLLAMA_URL,
        "models": [],
        "skipped_models": 0,
        "error": None,
        "can_start": bool(shutil.which("ollama")),
    }
    try:
        tags = ollama_api("/api/tags", timeout=3)
        provider["running"] = True
        try:
            ps = ollama_api("/api/ps", timeout=3).get("models", [])
        except Exception:
            ps = []
        running = {item.get("name") or item.get("model"): item for item in ps}

        def inspect(item):
            name = item.get("name") or item.get("model")
            try:
                show = ollama_api("/api/show", method="POST", payload={"model": name}, timeout=5)
            except Exception:
                show = {}
            capabilities = show.get("capabilities") or item.get("capabilities") or []
            if "tools" not in capabilities:
                return None
            details = show.get("details") or item.get("details") or {}
            running_info = running.get(name) or running.get(item.get("model")) or {}
            max_context = ollama_context_length(show)
            context_metadata = {"size_bytes": item.get("size"), "max_context_length": max_context}
            remember_model_context_metadata("ollama", name, context_metadata)
            return {
                "provider": "ollama",
                "key": name,
                "name": name,
                "size_bytes": item.get("size"),
                "size_label": format_bytes(item.get("size")),
                "params": details.get("parameter_size"),
                "architecture": details.get("family"),
                "format": details.get("format"),
                "quantization": details.get("quantization_level"),
                "max_context_length": max_context,
                "recommended_context_length": recommended_context_length(context_metadata),
                "tool_ready": True,
                "loaded": bool(running_info),
                "loaded_instances": [running_info] if running_info else [],
                "loaded_context_length": running_info.get("context_length"),
                "loaded_parallel": None,
                "vision": "vision" in capabilities,
                "capabilities": capabilities,
            }

        skipped = 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(inspect, tags.get("models", [])):
                if result is None:
                    skipped += 1
                else:
                    provider["models"].append(result)
        provider["skipped_models"] = skipped
    except Exception as exc:
        provider["error"] = str(exc)
    return provider


def scan_huggingface():
    root = Path.home() / ".cache" / "huggingface" / "hub"
    files = []
    total_size = 0
    if root.exists():
        for path in sorted(root.glob("models--*/snapshots/**/*.gguf"))[:50]:
            try:
                size = path.stat().st_size
            except OSError:
                size = None
            if size:
                total_size += size
            model_dir = path.relative_to(root).parts[0] if path.relative_to(root).parts else ""
            repo = model_dir.replace("models--", "").replace("--", "/")
            lmstudio_target = Path.home() / ".lmstudio" / "models" / repo / path.name
            files.append(
                {
                    "name": f"{repo}/{path.name}",
                    "path": str(path),
                    "size_bytes": size,
                    "size_label": format_bytes(size),
                    "imported_to_lmstudio": lmstudio_target.exists(),
                }
            )
    return {
        "id": "huggingface",
        "name": "Hugging Face cache",
        "installed": root.exists(),
        "running": None,
        "endpoint": str(root),
        "models": [],
        "files": files,
        "file_count": len(files),
        "total_file_size_bytes": total_size,
        "total_file_size_label": format_bytes(total_size) if total_size else "0 B",
        "skipped_models": 0,
        "error": None,
        "note": "Hugging Face is a model cache, not a running inference provider. Import these files into LM Studio or Ollama before selecting them.",
    }


def scan_providers():
    with ThreadPoolExecutor(max_workers=3) as pool:
        lm_future = pool.submit(scan_lmstudio)
        ol_future = pool.submit(scan_ollama)
        hf_future = pool.submit(scan_huggingface)
        providers = [lm_future.result(), ol_future.result(), hf_future.result()]
    return {
        "active": get_active_config(),
        "system": system_memory_info(),
        "providers": providers,
    }


def start_ollama():
    if not shutil.which("ollama"):
        raise RuntimeError("ollama CLI is not installed or not on PATH")
    try:
        ollama_api("/api/tags", timeout=1)
        return {"started": False, "running": True, "message": "Ollama is already running"}
    except Exception:
        pass
    subprocess.Popen(
        ["ollama", "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.time() + 12
    while time.time() < deadline:
        try:
            ollama_api("/api/tags", timeout=1)
            return {"started": True, "running": True, "message": "Ollama started"}
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("Ollama did not become ready within 12 seconds")


def import_huggingface_model(payload):
    raw_path = payload.get("path")
    if not raw_path:
        raise ValueError("path is required")
    hf_root = (Path.home() / ".cache" / "huggingface" / "hub").resolve()
    file_path = Path(os.path.abspath(os.path.expandvars(os.path.expanduser(str(raw_path)))))
    try:
        relative = file_path.relative_to(hf_root)
    except ValueError as exc:
        raise ValueError("only GGUF files inside the Hugging Face cache can be imported") from exc
    if file_path.suffix.lower() != ".gguf" or not file_path.is_file():
        raise ValueError("path must be an existing .gguf file in the Hugging Face cache")

    parts = relative.parts
    user_repo = "huggingface/imported"
    if parts and parts[0].startswith("models--"):
        name_parts = parts[0].split("--")
        if len(name_parts) >= 3:
            user_repo = f"{name_parts[1]}/{name_parts[2]}"

    target = Path.home() / ".lmstudio" / "models" / user_repo / file_path.name
    if target.exists():
        return {"ok": True, "already_imported": True, "target": str(target), "message": "Model is already imported into LM Studio"}

    lms = Path.home() / ".lmstudio" / "bin" / "lms"
    if not lms.exists():
        raise RuntimeError("LM Studio CLI not found at ~/.lmstudio/bin/lms")
    command = [str(lms), "import", str(file_path), "--user-repo", user_repo, "--hard-link", "-y"]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=180)
    output = (completed.stdout + completed.stderr).strip()
    if completed.returncode != 0:
        raise RuntimeError(output or f"lms import failed with exit code {completed.returncode}")
    return {"ok": True, "already_imported": False, "target": str(target), "message": output or "Imported into LM Studio"}


def positive_int(value, name):
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if number < 1:
        raise ValueError(f"{name} must be at least 1")
    return number


def optional_positive_int(value, name):
    if value in (None, "", 0, "0"):
        return 0
    return positive_int(value, name)


def nonnegative_int(value, name):
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if number < 0:
        raise ValueError(f"{name} must be at least 0")
    return number


def clean_settings(raw=None):
    settings = copy.deepcopy(DEFAULT_SETTINGS)
    current = get_active_config().get("settings") or {}
    settings.update(current)
    if raw:
        settings.update(raw)
    cleaned = copy.deepcopy(settings)
    cleaned["context_length"] = nonnegative_int(cleaned.get("context_length"), "context_length")
    for key in ["max_tokens", "parallel", "eval_batch_size", "keep_alive_minutes"]:
        cleaned[key] = positive_int(cleaned.get(key), key)
    cleaned["num_experts"] = optional_positive_int(cleaned.get("num_experts"), "num_experts")
    try:
        cleaned["temperature"] = float(cleaned.get("temperature"))
    except (TypeError, ValueError) as exc:
        raise ValueError("temperature must be a number") from exc
    for key in ["flash_attention", "offload_kv_cache_to_gpu", "unload_others"]:
        cleaned[key] = bool(cleaned.get(key))
    think = cleaned.get("think", False)
    if think is None:
        cleaned["think"] = None
    elif isinstance(think, bool):
        cleaned["think"] = think
    elif isinstance(think, str):
        normalized = think.strip().lower()
        if normalized in {"", "auto", "default", "model", "none", "null"}:
            cleaned["think"] = None
        elif normalized in {"true", "on", "yes", "1"}:
            cleaned["think"] = True
        elif normalized in {"false", "off", "no", "0"}:
            cleaned["think"] = False
        elif normalized in {"low", "medium", "high"}:
            cleaned["think"] = normalized
        else:
            raise ValueError("think must be false, true, low, medium, high, or model default")
    else:
        raise ValueError("think must be false, true, low, medium, high, or model default")
    return cleaned


def estimate_memory(model, settings, provider):
    metadata = normalized_context_metadata(model)
    size = metadata["size_bytes"]
    context_length = resolve_context_length(settings, metadata)
    parallel = positive_int(settings.get("parallel"), "parallel") if provider == "lmstudio" else 1
    kv_cache_estimate = context_length * parallel * 32768
    overhead = 1024 ** 3
    return {
        "model_size_bytes": size,
        "requested_context_length": int(settings.get("context_length") or 0),
        "effective_context_length": context_length,
        "context_auto": context_length_is_auto(settings.get("context_length")),
        "kv_cache_estimate_bytes": kv_cache_estimate,
        "overhead_estimate_bytes": overhead,
        "total_estimate_bytes": size + kv_cache_estimate + overhead,
    }


def resource_warnings(model, settings, provider):
    estimate = estimate_memory(model, settings, provider)
    memory = system_memory_info()
    total = memory.get("memory_total_bytes")
    available = memory.get("memory_available_estimate_bytes")
    warnings = []
    estimated = estimate["total_estimate_bytes"]
    if total:
        ratio = estimated / total
        if ratio >= 0.9:
            warnings.append(
                {
                    "level": "danger",
                    "text": f"Rough memory estimate is {format_bytes(estimated)}, about {ratio:.0%} of total RAM. This can severely overload the system.",
                }
            )
        elif ratio >= 0.7:
            warnings.append(
                {
                    "level": "warning",
                    "text": f"Rough memory estimate is {format_bytes(estimated)}, about {ratio:.0%} of total RAM.",
                }
            )
    if available and estimated > available:
        warnings.append(
            {
                "level": "warning",
                "text": f"Estimate {format_bytes(estimated)} is above the currently available memory estimate {format_bytes(available)}. macOS may reclaim some memory, but expect pressure or swapping.",
            }
        )
    max_context = model.get("max_context_length")
    effective_context_length = estimate["effective_context_length"]
    if max_context and effective_context_length > max_context:
        warnings.append(
            {
                "level": "warning",
                "text": f"Context length {effective_context_length} exceeds the advertised maximum {max_context}; the provider may reject or clamp it.",
            }
        )
    if settings.get("max_tokens") > effective_context_length:
        warnings.append(
            {
                "level": "warning",
                "text": "max_tokens is larger than context_length, so generation may be truncated or fail.",
            }
        )
    if provider == "lmstudio" and settings.get("parallel", 1) > 1:
        warnings.append(
            {
                "level": "warning",
                "text": "parallel above 1 multiplies context/KV-cache pressure. Use it only when you really need concurrent predictions.",
            }
        )
    return {"warnings": warnings, "estimate": estimate, "system": memory}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.links = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in {"p", "div", "br", "li", "tr", "section", "article", "header", "footer", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        if tag in {"p", "div", "li", "tr", "section", "article", "header", "footer", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self):
        raw = "".join(self.parts)
        raw = re.sub(r"[ \t\r\f\v]+", " ", raw)
        raw = re.sub(r"\n\s*\n+", "\n\n", raw)
        return raw.strip()


def json_result(**items):
    return items


def expand_path(path, base=None):
    candidate = Path(os.path.expandvars(os.path.expanduser(str(path))))
    if not candidate.is_absolute():
        base_path = expand_path(base) if base else workspace_path()
        candidate = base_path / candidate
    return candidate.resolve()


def list_folder(path, limit=200):
    folder = expand_path(path)
    limit = positive_int(limit, "limit")
    entries = []
    with os.scandir(folder) as scan:
        for entry in scan:
            try:
                stat = entry.stat()
                entries.append(
                    {
                        "name": entry.name,
                        "type": "folder" if entry.is_dir(follow_symlinks=False) else "file",
                        "size": stat.st_size,
                    }
                )
            except OSError as exc:
                entries.append({"name": entry.name, "error": str(exc)})
    entries.sort(key=lambda item: item.get("name", ""))
    truncated = len(entries) > limit
    return json_result(path=str(folder), entries=entries[:limit], truncated=truncated, count=len(entries))


def read_file(path, max_chars=20000):
    file_path = expand_path(path)
    max_chars = positive_int(max_chars, "max_chars")
    with open(file_path, "r", encoding="utf-8", errors="replace") as handle:
        content = handle.read(max_chars + 1)
    truncated = len(content) > max_chars
    if truncated:
        content = content[:max_chars]
    return json_result(path=str(file_path), content=content, truncated=truncated, characters=len(content))


def write_file(path, content, append=False):
    file_path = expand_path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append else "w"
    with open(file_path, mode, encoding="utf-8") as handle:
        written = handle.write(str(content))
    return json_result(path=str(file_path), written_characters=written, append=bool(append))


def create_folder(path):
    folder = expand_path(path)
    folder.mkdir(parents=True, exist_ok=True)
    return json_result(path=str(folder), created=True)


def edit_file(path, old_text, new_text, replace_all=False):
    file_path = expand_path(path)
    original = file_path.read_text(encoding="utf-8", errors="replace")
    old_text = str(old_text)
    if old_text == "":
        raise ValueError("old_text must not be empty")
    occurrences = original.count(old_text)
    if occurrences == 0:
        raise ValueError("old_text was not found in the file")
    if occurrences > 1 and not replace_all:
        raise ValueError(f"old_text occurs {occurrences} times; use replace_all or provide more context")
    replaced = original.replace(old_text, str(new_text), -1 if replace_all else 1)
    file_path.write_text(replaced, encoding="utf-8")
    return json_result(path=str(file_path), replacements=occurrences if replace_all else 1, changed=original != replaced)


def copy_path(source, destination, overwrite=False):
    source_path = expand_path(source)
    destination_path = expand_path(destination)
    if not source_path.exists():
        raise ValueError("source does not exist")
    if destination_path.exists() and not overwrite:
        raise ValueError("destination already exists; set overwrite to true")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    if source_path.is_dir():
        shutil.copytree(source_path, destination_path, dirs_exist_ok=bool(overwrite))
    else:
        shutil.copy2(source_path, destination_path)
    return json_result(source=str(source_path), destination=str(destination_path), copied=True)


def move_path(source, destination, overwrite=False):
    source_path = expand_path(source)
    destination_path = expand_path(destination)
    if not source_path.exists():
        raise ValueError("source does not exist")
    if destination_path.exists() and not overwrite:
        raise ValueError("destination already exists; set overwrite to true")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    moved = shutil.move(str(source_path), str(destination_path))
    return json_result(source=str(source_path), destination=str(Path(moved).resolve()), moved=True)


def find_files(root=".", pattern="*", max_results=500):
    folder = expand_path(root)
    max_results = positive_int(max_results, "max_results")
    matches = []
    truncated = False
    for path in sorted(folder.rglob(str(pattern))):
        matches.append({"path": str(path.resolve()), "type": "folder" if path.is_dir() else "file"})
        if len(matches) >= max_results:
            truncated = True
            break
    return json_result(root=str(folder), pattern=str(pattern), matches=matches, count=len(matches), truncated=truncated)


def search_files(root=".", pattern="", glob_pattern="*", max_results=200, context_lines=0, case_insensitive=False):
    folder = expand_path(root)
    max_results = positive_int(max_results, "max_results")
    context_lines = int(context_lines or 0)
    flags = re.IGNORECASE if case_insensitive else 0
    regex = re.compile(str(pattern), flags)
    matches = []
    errors = []
    scanned_files = 0
    for path in sorted(folder.rglob(str(glob_pattern))):
        if not path.is_file():
            continue
        scanned_files += 1
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception as exc:
            if len(errors) < 50:
                errors.append({"path": str(path.resolve()), "error": str(exc)})
            continue
        for index, line in enumerate(lines):
            if not regex.search(line):
                continue
            start = max(0, index - context_lines)
            end = min(len(lines), index + context_lines + 1)
            matches.append(
                {
                    "path": str(path.resolve()),
                    "line": index + 1,
                    "text": line,
                    "context": [{"line": n + 1, "text": lines[n]} for n in range(start, end)] if context_lines else [],
                }
            )
            if len(matches) >= max_results:
                return json_result(root=str(folder), matches=matches, count=len(matches), truncated=True, scanned_files=scanned_files, errors=errors)
    return json_result(root=str(folder), matches=matches, count=len(matches), truncated=False, scanned_files=scanned_files, errors=errors)


def run_shell_command(command, cwd=None, timeout_seconds=120, max_chars=30000):
    timeout_seconds = positive_int(timeout_seconds, "timeout_seconds")
    max_chars = positive_int(max_chars, "max_chars")
    workdir = expand_path(cwd or workspace_path())
    workdir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    try:
        completed = subprocess.run(
            str(command),
            cwd=str(workdir),
            shell=True,
            executable="/bin/bash" if Path("/bin/bash").exists() else None,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=os.environ.copy(),
        )
        stdout = completed.stdout[-max_chars:]
        stderr = completed.stderr[-max_chars:]
        return json_result(
            command=str(command),
            cwd=str(workdir),
            exit_code=completed.returncode,
            stdout=stdout,
            stderr=stderr,
            stdout_truncated=len(completed.stdout) > max_chars,
            stderr_truncated=len(completed.stderr) > max_chars,
            timed_out=False,
            seconds=round(time.time() - started, 3),
        )
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or "")
        stderr = (exc.stderr or "")
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        return json_result(
            command=str(command),
            cwd=str(workdir),
            exit_code=None,
            stdout=stdout[-max_chars:],
            stderr=stderr[-max_chars:],
            timed_out=True,
            timeout_seconds=timeout_seconds,
            seconds=round(time.time() - started, 3),
        )


background_jobs = {}
background_jobs_lock = threading.Lock()


def start_background_command(command, cwd=None, output_path=None):
    workdir = expand_path(cwd or workspace_path())
    workdir.mkdir(parents=True, exist_ok=True)
    job_id = secrets.token_hex(6)
    if output_path:
        log_path = expand_path(output_path)
    else:
        log_path = Path(tempfile.gettempdir()) / f"local-llm-agent-{job_id}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    output_handle = open(log_path, "ab", buffering=0)
    process = subprocess.Popen(
        str(command),
        cwd=str(workdir),
        shell=True,
        executable="/bin/bash" if Path("/bin/bash").exists() else None,
        stdout=output_handle,
        stderr=subprocess.STDOUT,
        env=os.environ.copy(),
        start_new_session=True,
    )
    with background_jobs_lock:
        background_jobs[job_id] = {
            "process": process,
            "output_handle": output_handle,
            "output_path": log_path,
            "command": str(command),
            "cwd": workdir,
            "started_at": time.time(),
            "output_closed": False,
        }
    return json_result(job_id=job_id, pid=process.pid, command=str(command), cwd=str(workdir), output_path=str(log_path), started=True)


def check_background_command(job_id, max_chars=12000):
    max_chars = positive_int(max_chars, "max_chars")
    with background_jobs_lock:
        job = background_jobs.get(str(job_id))
    if not job:
        raise ValueError("unknown job_id")
    process = job["process"]
    exit_code = process.poll()
    running = exit_code is None
    if not running and not job.get("output_closed"):
        try:
            job["output_handle"].close()
        except Exception:
            pass
        job["output_closed"] = True
    output_path = job["output_path"]
    output = ""
    truncated = False
    try:
        raw = output_path.read_bytes()
        truncated = len(raw) > max_chars
        output = raw[-max_chars:].decode("utf-8", errors="replace")
    except OSError as exc:
        output = f"could not read output: {exc}"
    return json_result(
        job_id=str(job_id),
        pid=process.pid,
        command=job["command"],
        cwd=str(job["cwd"]),
        running=running,
        exit_code=exit_code,
        output_path=str(output_path),
        output=output,
        output_truncated=truncated,
        seconds=round(time.time() - job["started_at"], 3),
    )


def list_processes(filter_text="", limit=100):
    limit = positive_int(limit, "limit")
    completed = subprocess.run(
        ["ps", "-axo", "pid=,stat=,pcpu=,pmem=,comm=,args="],
        capture_output=True,
        text=True,
        timeout=10,
    )
    filter_text = str(filter_text).lower()
    processes = []
    for line in completed.stdout.splitlines():
        if filter_text and filter_text not in line.lower():
            continue
        match = re.match(r"\s*(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(.*)", line)
        if not match:
            continue
        pid, stat, cpu, mem, command, args = match.groups()
        processes.append(
            {
                "pid": int(pid),
                "state": stat,
                "cpu_percent": cpu,
                "memory_percent": mem,
                "command": command,
                "args": args,
            }
        )
        if len(processes) >= limit:
            break
    return json_result(processes=processes, count=len(processes), filter=filter_text)


def stop_process(pid, signal_name="TERM"):
    pid = positive_int(pid, "pid")
    signals = {
        "TERM": signal.SIGTERM,
        "KILL": signal.SIGKILL,
        "INT": signal.SIGINT,
        "HUP": signal.SIGHUP,
    }
    signal_name = str(signal_name).upper()
    if signal_name not in signals:
        raise ValueError("signal_name must be one of TERM, KILL, INT, or HUP")
    os.kill(pid, signals[signal_name])
    return json_result(pid=pid, signal=signal_name, sent=True)


def get_system_status():
    disk = shutil.disk_usage(BASE_DIR)
    loaded = []
    try:
        loaded = lmstudio_models().get("data", [])
    except Exception:
        pass
    return json_result(
        platform=platform.platform(),
        machine=platform.machine(),
        python_version=platform.python_version(),
        cpu_count=os.cpu_count(),
        cwd=str(workspace_path()),
        memory=system_memory_info(),
        disk={"total_bytes": disk.total, "used_bytes": disk.used, "free_bytes": disk.free},
        lmstudio_loaded_models=loaded,
    )


def decode_body(raw, content_type):
    charset = "utf-8"
    match = re.search(r"charset=([^;]+)", content_type or "", re.I)
    if match:
        charset = match.group(1).strip().strip('"')
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def fetch_url(url, max_chars=20000, max_bytes=1000000):
    max_chars = positive_int(max_chars, "max_chars")
    max_bytes = positive_int(max_bytes, "max_bytes")
    request = urllib.request.Request(str(url), headers={"User-Agent": "lmstudio-local-agent/1.0"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
        raw = response.read(max_bytes + 1)
        status = getattr(response, "status", None)
        final_url = response.geturl()
        content_type = response.headers.get("content-type", "")
    bytes_truncated = len(raw) > max_bytes
    raw = raw[:max_bytes]
    body = decode_body(raw, content_type)
    links = []
    if "html" in content_type.lower() or "<html" in body[:1000].lower():
        parser = PageParser()
        parser.feed(body)
        text = parser.text()
        links = parser.links
    else:
        text = body
    text_truncated = len(text) > max_chars
    if text_truncated:
        text = text[:max_chars]
    return json_result(
        url=str(url),
        final_url=final_url,
        status=status,
        content_type=content_type,
        text=text,
        links=links[:200],
        truncated=text_truncated or bytes_truncated,
    )


def download_file(url, path, max_bytes=50000000):
    max_bytes = positive_int(max_bytes, "max_bytes")
    request = urllib.request.Request(str(url), headers={"User-Agent": "lmstudio-local-agent/1.0"})
    target = expand_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
        raw = response.read(max_bytes + 1)
        status = getattr(response, "status", None)
        final_url = response.geturl()
        content_type = response.headers.get("content-type", "")
    truncated = len(raw) > max_bytes
    target.write_bytes(raw[:max_bytes])
    return json_result(
        url=str(url),
        final_url=final_url,
        path=str(target),
        status=status,
        content_type=content_type,
        bytes_written=min(len(raw), max_bytes),
        truncated=truncated,
    )


def crawl_website(start_url, max_pages=5, max_chars_per_page=12000, same_site_only=True):
    max_pages = positive_int(max_pages, "max_pages")
    start_url = str(start_url)
    queue = [start_url]
    seen = set()
    pages = []
    errors = []
    start_host = urllib.parse.urlparse(start_url).netloc.lower()

    while queue and len(pages) < max_pages:
        url = urllib.parse.urldefrag(queue.pop(0))[0]
        if url in seen:
            continue
        seen.add(url)
        try:
            page = fetch_url(url, max_chars=max_chars_per_page)
            pages.append(page)
            final_host = urllib.parse.urlparse(page.get("final_url", url)).netloc.lower()
            for link in page.get("links", []):
                absolute = urllib.parse.urljoin(page.get("final_url", url), link)
                absolute = urllib.parse.urldefrag(absolute)[0]
                parsed = urllib.parse.urlparse(absolute)
                if parsed.scheme not in {"http", "https"}:
                    continue
                if same_site_only and parsed.netloc.lower() not in {start_host, final_host}:
                    continue
                if absolute not in seen and absolute not in queue:
                    queue.append(absolute)
        except Exception as exc:
            errors.append({"url": url, "error": str(exc)})

    return json_result(
        start_url=start_url,
        pages_crawled=len(pages),
        pages=pages,
        errors=errors,
        queued_urls_remaining=len(queue),
        same_site_only=bool(same_site_only),
    )


def web_search(query, max_results=8):
    max_results = positive_int(max_results, "max_results")
    url = "https://www.bing.com/search?" + urllib.parse.urlencode({"q": str(query), "format": "rss", "count": max_results})
    request = urllib.request.Request(url, headers={"User-Agent": "lmstudio-local-agent/1.0"})
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
        raw = response.read(500000)
    root = ET.fromstring(raw)
    results = []
    for item in root.findall(".//item")[:max_results]:
        results.append(
            {
                "title": item.findtext("title") or "",
                "url": item.findtext("link") or "",
                "description": item.findtext("description") or "",
            }
        )
    return json_result(query=str(query), results=results, count=len(results))


def open_in_browser(url):
    url = str(url)
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https", "file"}:
        raise ValueError("url must use http, https, or file")
    if platform.system() == "Darwin":
        subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif platform.system() == "Windows":
        os.startfile(url)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return json_result(url=url, opened=True)


def tool_schema(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


TOOLS = [
    tool_schema(
        "list_folder",
        "List files and subfolders in a folder.",
        {
            "path": {"type": "string", "description": "Folder path."},
            "limit": {"type": "integer", "description": "Maximum entries to return.", "default": 200},
        },
        ["path"],
    ),
    tool_schema(
        "read_file",
        "Read a UTF-8 text file.",
        {
            "path": {"type": "string", "description": "File path."},
            "max_chars": {"type": "integer", "description": "Maximum characters to return.", "default": 20000},
        },
        ["path"],
    ),
    tool_schema(
        "write_file",
        "Write text to a file. Overwrites by default; set append to true to append. Parent folders are created.",
        {
            "path": {"type": "string", "description": "File path."},
            "content": {"type": "string", "description": "Exact text to write."},
            "append": {"type": "boolean", "description": "Append instead of overwrite.", "default": False},
        },
        ["path", "content"],
    ),
    tool_schema(
        "edit_file",
        "Replace exact text in a UTF-8 file. Use enough old_text context to make the edit unique unless replace_all is true.",
        {
            "path": {"type": "string", "description": "File path."},
            "old_text": {"type": "string", "description": "Existing text to replace."},
            "new_text": {"type": "string", "description": "Replacement text."},
            "replace_all": {"type": "boolean", "description": "Replace every occurrence.", "default": False},
        },
        ["path", "old_text", "new_text"],
    ),
    tool_schema(
        "copy_path",
        "Copy a file or folder to a destination.",
        {
            "source": {"type": "string", "description": "Existing file or folder."},
            "destination": {"type": "string", "description": "Destination path."},
            "overwrite": {"type": "boolean", "description": "Allow replacing or merging into an existing destination.", "default": False},
        },
        ["source", "destination"],
    ),
    tool_schema(
        "move_path",
        "Move or rename a file or folder.",
        {
            "source": {"type": "string", "description": "Existing file or folder."},
            "destination": {"type": "string", "description": "Destination path."},
            "overwrite": {"type": "boolean", "description": "Allow replacing an existing destination.", "default": False},
        },
        ["source", "destination"],
    ),
    tool_schema(
        "create_folder",
        "Create a folder, including missing parent folders.",
        {"path": {"type": "string", "description": "Folder path."}},
        ["path"],
    ),
    tool_schema(
        "find_files",
        "Find files or folders below a root using a glob pattern such as *.py or **/*.md.",
        {
            "root": {"type": "string", "description": "Starting folder.", "default": "."},
            "pattern": {"type": "string", "description": "Glob filename/path pattern.", "default": "*"},
            "max_results": {"type": "integer", "description": "Maximum results.", "default": 500},
        },
        [],
    ),
    tool_schema(
        "search_files",
        "Search UTF-8 text files below a root using a regular expression.",
        {
            "root": {"type": "string", "description": "Starting folder.", "default": "."},
            "pattern": {"type": "string", "description": "Regular expression to search for."},
            "glob_pattern": {"type": "string", "description": "Only search matching file names, such as *.py.", "default": "*"},
            "max_results": {"type": "integer", "description": "Maximum matching lines.", "default": 200},
            "context_lines": {"type": "integer", "description": "Lines before and after each match.", "default": 0},
            "case_insensitive": {"type": "boolean", "description": "Match without regard to case.", "default": False},
        },
        ["pattern"],
    ),
    tool_schema(
        "fetch_url",
        "Fetch one web page or text web resource and return extracted text plus links.",
        {
            "url": {"type": "string", "description": "HTTP or HTTPS URL."},
            "max_chars": {"type": "integer", "description": "Maximum text characters to return.", "default": 20000},
        },
        ["url"],
    ),
    tool_schema(
        "download_file",
        "Download binary or text content from a URL into a local file.",
        {
            "url": {"type": "string", "description": "HTTP or HTTPS URL."},
            "path": {"type": "string", "description": "Local destination file path."},
            "max_bytes": {"type": "integer", "description": "Maximum bytes to download.", "default": 50000000},
        },
        ["url", "path"],
    ),
    tool_schema(
        "crawl_website",
        "Breadth-first crawl web pages starting from a URL and return extracted text plus links for each page.",
        {
            "start_url": {"type": "string", "description": "HTTP or HTTPS URL where crawling starts."},
            "max_pages": {"type": "integer", "description": "Maximum pages to crawl.", "default": 5},
            "max_chars_per_page": {"type": "integer", "description": "Maximum text characters per page.", "default": 12000},
            "same_site_only": {"type": "boolean", "description": "Only follow links on the starting site.", "default": True},
        },
        ["start_url"],
    ),
    tool_schema(
        "web_search",
        "Search the web and return titles, URLs, and snippets.",
        {
            "query": {"type": "string", "description": "Search query."},
            "max_results": {"type": "integer", "description": "Maximum results.", "default": 8},
        },
        ["query"],
    ),
    tool_schema(
        "open_in_browser",
        "Open an HTTP, HTTPS, or file URL in the user's default browser.",
        {"url": {"type": "string", "description": "URL to open."}},
        ["url"],
    ),
    tool_schema(
        "run_shell_command",
        "Run a shell command directly with the current user's permissions and return stdout, stderr, and exit code.",
        {
            "command": {"type": "string", "description": "Shell command to execute."},
            "cwd": {"type": "string", "description": "Working directory. Defaults to the agent project directory."},
            "timeout_seconds": {"type": "integer", "description": "Maximum runtime before the process is terminated.", "default": 120},
            "max_chars": {"type": "integer", "description": "Maximum output characters per stream.", "default": 30000},
        },
        ["command"],
    ),
    tool_schema(
        "start_background_command",
        "Start a shell command in the background and write combined output to a log file.",
        {
            "command": {"type": "string", "description": "Shell command to start."},
            "cwd": {"type": "string", "description": "Working directory. Defaults to the agent project directory."},
            "output_path": {"type": "string", "description": "Optional output log path."},
        },
        ["command"],
    ),
    tool_schema(
        "check_background_command",
        "Check whether a background command is still running and return its log output.",
        {
            "job_id": {"type": "string", "description": "Job ID returned by start_background_command."},
            "max_chars": {"type": "integer", "description": "Maximum log characters to return.", "default": 12000},
        },
        ["job_id"],
    ),
    tool_schema(
        "list_processes",
        "List running processes with PID, state, CPU, memory, command, and arguments.",
        {
            "filter_text": {"type": "string", "description": "Only include processes containing this text."},
            "limit": {"type": "integer", "description": "Maximum processes.", "default": 100},
        },
        [],
    ),
    tool_schema(
        "stop_process",
        "Send TERM, KILL, INT, or HUP to a process by PID.",
        {
            "pid": {"type": "integer", "description": "Process ID."},
            "signal_name": {"type": "string", "description": "TERM, KILL, INT, or HUP.", "default": "TERM"},
        },
        ["pid"],
    ),
    tool_schema(
        "get_system_status",
        "Return platform, CPU, memory, disk, working directory, and loaded LM Studio model information.",
        {},
        [],
    ),
]

TOOL_FUNCTIONS = {
    "list_folder": list_folder,
    "read_file": read_file,
    "write_file": write_file,
    "edit_file": edit_file,
    "copy_path": copy_path,
    "move_path": move_path,
    "create_folder": create_folder,
    "find_files": find_files,
    "search_files": search_files,
    "fetch_url": fetch_url,
    "download_file": download_file,
    "crawl_website": crawl_website,
    "web_search": web_search,
    "open_in_browser": open_in_browser,
    "run_shell_command": run_shell_command,
    "start_background_command": start_background_command,
    "check_background_command": check_background_command,
    "list_processes": list_processes,
    "stop_process": stop_process,
    "get_system_status": get_system_status,
}

TOOL_GROUPS = {
    "files": {
        "label": "Files and folders",
        "description": "Read, write, edit, create, list, find, and search local files and folders.",
        "tools": ["list_folder", "read_file", "write_file", "edit_file", "copy_path", "move_path", "create_folder", "find_files", "search_files"],
    },
    "web": {
        "label": "Web",
        "description": "Fetch pages, crawl sites, search the web, and open URLs in the browser.",
        "tools": ["fetch_url", "download_file", "crawl_website", "web_search", "open_in_browser"],
    },
    "shell": {
        "label": "Shell commands",
        "description": "Run commands directly with the current user's permissions.",
        "tools": ["run_shell_command", "start_background_command", "check_background_command"],
    },
    "system": {
        "label": "System and processes",
        "description": "Inspect system status and list or signal local processes.",
        "tools": ["list_processes", "stop_process", "get_system_status"],
    },
}

CAPABILITY_PRESETS = {
    "files_web": {"files": True, "web": True, "shell": False, "system": False},
    "coding": {"files": True, "web": True, "shell": True, "system": False},
    "maximum": {"files": True, "web": True, "shell": True, "system": True},
}

DEFAULT_AGENT_CAPABILITIES = copy.deepcopy(CAPABILITY_PRESETS["maximum"])


def clean_agent_capabilities(raw=None):
    config = get_active_config()
    enabled = {group: bool(config.get("agent_capabilities", {}).get(group, True)) for group in TOOL_GROUPS}
    if raw:
        for group in TOOL_GROUPS:
            if group in raw:
                enabled[group] = bool(raw[group])
    return enabled


def enabled_tool_names():
    enabled = clean_agent_capabilities()
    names = []
    for group, info in TOOL_GROUPS.items():
        if enabled.get(group):
            names.extend(info["tools"])
    return set(names)


def enabled_tools():
    names = enabled_tool_names()
    return [tool for tool in TOOLS if tool["function"]["name"] in names]


def capability_payload():
    enabled = clean_agent_capabilities()
    groups = []
    for key, info in TOOL_GROUPS.items():
        groups.append(
            {
                "id": key,
                "label": info["label"],
                "description": info["description"],
                "enabled": bool(enabled.get(key)),
                "tools": info["tools"],
            }
        )
    return {
        "capabilities": enabled,
        "groups": groups,
        "presets": CAPABILITY_PRESETS,
        "tool_count": len(enabled_tool_names()),
    }


def current_system_prompt():
    enabled = clean_agent_capabilities()
    group_lines = [
        f"{group}: {'enabled' if enabled.get(group) else 'disabled'} ({', '.join(info['tools'])})"
        for group, info in TOOL_GROUPS.items()
    ]
    return (
        SYSTEM_PROMPT
        + "\n\nCurrent workspace: "
        + str(workspace_path())
        + "\nRelative file paths and shell commands default to this workspace. Do not modify the Local LLM Agent "
        "source code, handoff, roadmap, license, or other unrelated project files unless the user explicitly asks."
        + "\n\nCurrent tool capabilities:\n- "
        + "\n- ".join(group_lines)
        + "\nOnly use tools that are enabled. If a needed capability is disabled, tell the user which setting to enable. "
        "Shell and process tools execute directly with the current user's operating-system permissions."
    )


def content_to_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        pieces = []
        for item in content:
            if isinstance(item, dict):
                pieces.append(str(item.get("text", "")))
            else:
                pieces.append(str(item))
        return "".join(pieces)
    return str(content)


def message_thinking_text(message):
    for key in ["thinking", "reasoning_content", "reasoning"]:
        value = message.get(key)
        if value:
            if isinstance(value, (dict, list)):
                return json.dumps(value, ensure_ascii=False)
            return content_to_text(value)
    return ""


def provider_response_metadata(completion):
    raw = completion.get("raw_provider_response") if isinstance(completion.get("raw_provider_response"), dict) else completion
    keys = [
        "id",
        "model",
        "created",
        "created_at",
        "done",
        "done_reason",
        "total_duration",
        "load_duration",
        "prompt_eval_count",
        "prompt_eval_duration",
        "eval_count",
        "eval_duration",
        "usage",
        "system_fingerprint",
    ]
    return {key: raw.get(key) for key in keys if key in raw}


def convert_messages_for_ollama(messages):
    converted = []
    for message in messages:
        item = copy.deepcopy(message)
        if item.get("role") == "assistant" and item.get("tool_calls"):
            for call in item["tool_calls"]:
                function = call.get("function") or {}
                arguments = function.get("arguments")
                if isinstance(arguments, str):
                    try:
                        function["arguments"] = json.loads(arguments)
                    except Exception:
                        function["arguments"] = {}
        if item.get("role") == "tool" and item.get("name"):
            item["tool_name"] = item.get("name")
        converted.append(item)
    return converted


def lmstudio_reasoning_effort(think):
    if think is None:
        return None
    if think is False:
        return "none"
    if think is True:
        return "medium"
    return str(think)


def lmstudio_chat_request(messages, config):
    settings = config["settings"]
    payload = {
        "model": config["model"],
        "messages": messages,
        "temperature": settings["temperature"],
        "max_tokens": settings["max_tokens"],
    }
    reasoning_effort = lmstudio_reasoning_effort(settings.get("think", False))
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    tools = enabled_tools()
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    headers = {"Content-Type": "application/json"}
    if LM_API_TOKEN:
        headers["Authorization"] = f"Bearer {LM_API_TOKEN}"
    return http_json(
        "POST",
        f"{LM_STUDIO_URL}/chat/completions",
        payload=payload,
        headers=headers,
        timeout=LM_TIMEOUT,
    )


def ollama_chat_request(messages, config):
    settings = config["settings"]
    context_length = resolve_context_length(settings, provider="ollama", model_key=config["model"])
    payload = {
        "model": config["model"],
        "messages": convert_messages_for_ollama(messages),
        "stream": False,
        "options": {
            "num_ctx": context_length,
            "temperature": settings["temperature"],
            "num_predict": settings["max_tokens"],
        },
        "keep_alive": f"{settings['keep_alive_minutes']}m",
    }
    think = settings.get("think", False)
    if think is not None:
        payload["think"] = think
    tools = enabled_tools()
    if tools:
        payload["tools"] = tools
    data = ollama_api("/api/chat", method="POST", payload=payload, timeout=LM_TIMEOUT)
    return {"choices": [{"message": data.get("message") or {}}], "raw_provider_response": data}


def chat_request(messages):
    config = get_active_config()
    provider = config.get("provider")
    if provider == "ollama":
        return ollama_chat_request(messages, config)
    if provider == "lmstudio":
        return lmstudio_chat_request(messages, config)
    raise RuntimeError(f"Unknown active provider: {provider}")


def fallback_tool_calls(content):
    text = (content or "").strip()
    candidates = []
    if text.startswith("{") and text.endswith("}"):
        candidates.append(text)
    candidates.extend(match.group(1).strip() for match in re.finditer(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", text, re.S))
    calls = []
    for index, candidate in enumerate(candidates):
        try:
            parsed = json.loads(candidate)
        except Exception:
            continue
        name = parsed.get("name")
        arguments = parsed.get("arguments") or {}
        if name in enabled_tool_names() and isinstance(arguments, dict):
            calls.append(
                {
                    "id": f"fallback_tool_call_{index + 1}",
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(arguments)},
                }
            )
            break
    return calls


def normalize_tool_calls(message):
    normalized = []
    for index, call in enumerate(message.get("tool_calls") or []):
        function = call.get("function") or {}
        normalized.append(
            {
                "id": call.get("id") or f"tool_call_{index + 1}",
                "type": "function",
                "function": {
                    "name": function.get("name") or "",
                    "arguments": function.get("arguments")
                    if isinstance(function.get("arguments"), str)
                    else json.dumps(function.get("arguments") or {}),
                },
            }
        )
    if not normalized:
        normalized = fallback_tool_calls(content_to_text(message.get("content")))
    return normalized


def execute_tool(name, arguments):
    if name not in enabled_tool_names():
        return {"error": f"Tool is disabled or unknown: {name}"}
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return function(**arguments)
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def compact_json(value, limit=1600):
    text = json.dumps(value, ensure_ascii=False)
    if len(text) > limit:
        return text[:limit] + "…"
    return text


conversation_lock = threading.Lock()
conversation = [{"role": "system", "content": current_system_prompt()}]


def sync_conversation_system_prompt():
    with conversation_lock:
        if conversation and conversation[0].get("role") == "system":
            conversation[0]["content"] = current_system_prompt()


def reset_conversation():
    global conversation
    with conversation_lock:
        conversation = [{"role": "system", "content": current_system_prompt()}]


def markdown_preview_for_tool(name, arguments, result):
    if result.get("error"):
        return None
    path = str(arguments.get("path") or result.get("path") or "")
    if not path.lower().endswith(".md"):
        return None
    content = None
    if name == "write_file":
        content = str(arguments.get("content", ""))
    elif name == "read_file":
        content = str(result.get("content", ""))
    if content is None:
        return None
    truncated = len(content) > 50000
    return {"path": path, "content": content[:50000], "truncated": truncated}


def xcode_environment_preflight(user_text, trace_id):
    text = user_text.lower()
    apple_tooling = re.search(r"\b(xcode|xcodebuild|swiftui|swift package|ios|ipados|iphone|ipad)\b", text)
    action = re.search(r"\b(build|check|code|create|develop|fix|install|installed|make|open|setup|test|use|verify)\b", text)
    if not apple_tooling or not action or "run_shell_command" not in enabled_tool_names():
        return None
    arguments = {
        "command": (
            "printf 'xcodebuild: '; command -v xcodebuild || true; "
            "xcodebuild -version 2>&1 || true; "
            "printf 'developer-dir: '; xcode-select -p 2>&1 || true; "
            "printf 'first-launch-status: '; xcodebuild -checkFirstLaunchStatus 2>&1 || true"
        ),
        "timeout_seconds": 30,
    }
    record_workflow_event(
        "tool_call",
        {"round": 0, "tool": "run_shell_command", "raw_arguments": arguments, "call_id": "xcode_environment_preflight"},
        trace_id=trace_id,
    )
    result = execute_tool("run_shell_command", arguments)
    record_workflow_event(
        "tool_result",
        {"round": 0, "tool": "run_shell_command", "arguments": arguments, "result": result, "call_id": "xcode_environment_preflight"},
        trace_id=trace_id,
    )
    activity = {
        "round": 0,
        "tool": "run_shell_command",
        "arguments": arguments,
        "result_preview": compact_json(result),
    }
    note = (
        "Environment preflight already checked the local Xcode toolchain. "
        "Use this result instead of asking the user to check or install Xcode again:\n"
        + json.dumps(result, ensure_ascii=False, indent=2)
    )
    return note, activity


def run_agent_steps(user_text, trace_id):
    global conversation
    with conversation_lock:
        if conversation and conversation[0].get("role") == "system":
            conversation[0]["content"] = current_system_prompt()
        conversation.append({"role": "user", "content": user_text})
        activity = []
        markdown_previews = []
        preflight = xcode_environment_preflight(user_text, trace_id)
        if preflight:
            note, activity_item = preflight
            conversation.append({"role": "system", "content": note})
            activity.append(activity_item)

        for round_number in range(MAX_TOOL_ROUNDS):
            record_workflow_event(
                "model_request",
                {"round": round_number + 1, "messages": copy.deepcopy(conversation)},
                trace_id=trace_id,
            )
            completion = chat_request(conversation)
            choice = (completion.get("choices") or [{}])[0]
            message = choice.get("message") or {}
            text = content_to_text(message.get("content"))
            tool_calls = normalize_tool_calls(message)
            record_workflow_event(
                "model_response",
                {
                    "round": round_number + 1,
                    "content": text,
                    "thinking": message_thinking_text(message),
                    "tool_calls": tool_calls,
                    "finish_reason": choice.get("finish_reason"),
                    "provider_metadata": provider_response_metadata(completion),
                },
                trace_id=trace_id,
            )

            assistant_message = {"role": "assistant", "content": text}
            if tool_calls:
                assistant_message["tool_calls"] = tool_calls
            conversation.append(assistant_message)

            if not tool_calls:
                return {
                    "reply": text,
                    "activity": activity,
                    "markdown_previews": markdown_previews,
                    "rounds": round_number + 1,
                }

            for call in tool_calls:
                name = call["function"]["name"]
                raw_arguments = call["function"].get("arguments") or "{}"
                record_workflow_event(
                    "tool_call",
                    {"round": round_number + 1, "tool": name, "raw_arguments": raw_arguments, "call_id": call.get("id")},
                    trace_id=trace_id,
                )
                try:
                    arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
                    if not isinstance(arguments, dict):
                        raise ValueError("tool arguments must be a JSON object")
                except Exception as exc:
                    arguments = {}
                    result = {"error": f"Invalid tool arguments: {exc}", "raw_arguments": raw_arguments}
                else:
                    result = execute_tool(name, arguments)
                record_workflow_event(
                    "tool_result",
                    {"round": round_number + 1, "tool": name, "arguments": arguments, "result": result, "call_id": call.get("id")},
                    trace_id=trace_id,
                )

                preview = markdown_preview_for_tool(name, arguments, result)
                if preview:
                    markdown_previews.append(preview)
                activity.append(
                    {
                        "round": round_number + 1,
                        "tool": name,
                        "arguments": arguments,
                        "result_preview": compact_json(result),
                    }
                )
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "name": name,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        return {
            "reply": f"Stopped after {MAX_TOOL_ROUNDS} tool rounds without a final answer.",
            "activity": activity,
            "markdown_previews": markdown_previews,
            "rounds": MAX_TOOL_ROUNDS,
        }


def run_agent(user_text):
    trace_id = new_trace_id()
    active = get_active_config()
    record_workflow_event(
        "workflow_started",
        {
            "user_prompt": user_text,
            "system_prompt": current_system_prompt(),
            "workspace": active.get("workspace"),
            "settings": active.get("settings"),
            "capabilities": active.get("agent_capabilities"),
        },
        trace_id=trace_id,
    )
    try:
        result = run_agent_steps(user_text, trace_id)
    except Exception as exc:
        record_workflow_event(
            "workflow_failed",
            {"error": f"{type(exc).__name__}: {exc}"},
            trace_id=trace_id,
        )
        raise
    record_workflow_event("workflow_finished", result, trace_id=trace_id)
    result["trace_id"] = trace_id
    return result


def model_is_tool_ready_lmstudio(item):
    return item.get("type") == "llm" and (item.get("capabilities") or {}).get("trained_for_tool_use") is True


def unload_all_lmstudio_models():
    data = lmstudio_api("/api/v1/models", timeout=10)
    unloaded = []
    errors = []
    for item in data.get("models", []):
        for instance in item.get("loaded_instances") or []:
            instance_id = instance.get("id")
            if not instance_id:
                continue
            try:
                lmstudio_api("/api/v1/models/unload", method="POST", payload={"instance_id": instance_id}, timeout=30)
                unloaded.append(instance_id)
            except Exception as exc:
                errors.append(f"{instance_id}: {exc}")
    return unloaded, errors


def unload_all_ollama_models(except_model=None):
    running = ollama_api("/api/ps", timeout=5).get("models", [])
    unloaded = []
    errors = []
    for item in running:
        name = item.get("name") or item.get("model")
        if not name or name == except_model:
            continue
        try:
            ollama_api("/api/generate", method="POST", payload={"model": name, "keep_alive": 0, "stream": False}, timeout=30)
            unloaded.append(name)
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    return unloaded, errors


def load_lmstudio_model(model_key, settings):
    data = lmstudio_api("/api/v1/models", timeout=10)
    models = data.get("models", [])
    selected = next((item for item in models if item.get("key") == model_key), None)
    if not selected:
        raise RuntimeError(f"LM Studio model not found: {model_key}")
    if not model_is_tool_ready_lmstudio(selected):
        raise RuntimeError(f"LM Studio model is not marked tool-use ready: {model_key}")

    context_metadata = {
        "size_bytes": selected.get("size_bytes"),
        "max_context_length": selected.get("max_context_length"),
    }
    remember_model_context_metadata("lmstudio", model_key, context_metadata)
    effective_context_length = resolve_context_length(settings, context_metadata)
    resource_info = resource_warnings(context_metadata, settings, "lmstudio")

    unloaded = []
    unload_errors = []
    if settings["unload_others"]:
        try:
            cross_unloaded, cross_errors = unload_all_ollama_models()
            unloaded.extend(cross_unloaded)
            unload_errors.extend(cross_errors)
        except Exception as exc:
            unload_errors.append(f"ollama: {exc}")

    for item in models:
        for instance in item.get("loaded_instances") or []:
            if settings["unload_others"] or item.get("key") == model_key:
                instance_id = instance.get("id")
                if instance_id:
                    try:
                        lmstudio_api("/api/v1/models/unload", method="POST", payload={"instance_id": instance_id}, timeout=30)
                        unloaded.append(instance_id)
                    except Exception as exc:
                        unload_errors.append(f"{instance_id}: {exc}")

    payload = {
        "model": model_key,
        "context_length": effective_context_length,
        "parallel": settings["parallel"],
        "eval_batch_size": settings["eval_batch_size"],
        "flash_attention": settings["flash_attention"],
        "offload_kv_cache_to_gpu": settings["offload_kv_cache_to_gpu"],
        "echo_load_config": True,
    }
    if settings.get("num_experts"):
        payload["num_experts"] = settings["num_experts"]
    response = lmstudio_api("/api/v1/models/load", method="POST", payload=payload, timeout=180)
    active = set_active_config("lmstudio", model_key, settings)
    return {
        "ok": True,
        "provider": "lmstudio",
        "model": model_key,
        "active": active,
        "requested_context_length": settings["context_length"],
        "effective_context_length": effective_context_length,
        "context_auto": context_length_is_auto(settings["context_length"]),
        "unloaded": unloaded,
        "unload_errors": unload_errors,
        "load_response": response,
        **resource_info,
    }


def load_ollama_model(model_key, settings):
    tags = ollama_api("/api/tags", timeout=5)
    selected = next((item for item in tags.get("models", []) if (item.get("name") or item.get("model")) == model_key), None)
    if not selected:
        raise RuntimeError(f"Ollama model not found: {model_key}")
    show = ollama_api("/api/show", method="POST", payload={"model": model_key}, timeout=8)
    capabilities = show.get("capabilities") or selected.get("capabilities") or []
    if "tools" not in capabilities:
        raise RuntimeError(f"Ollama model is not marked tool-use ready: {model_key}")

    context_metadata = {
        "size_bytes": selected.get("size"),
        "max_context_length": ollama_context_length(show),
    }
    remember_model_context_metadata("ollama", model_key, context_metadata)
    effective_context_length = resolve_context_length(settings, context_metadata)
    resource_info = resource_warnings(context_metadata, settings, "ollama")

    unloaded = []
    unload_errors = []
    if settings["unload_others"]:
        try:
            cross_unloaded, cross_errors = unload_all_lmstudio_models()
            unloaded.extend(cross_unloaded)
            unload_errors.extend(cross_errors)
        except Exception as exc:
            unload_errors.append(f"lmstudio: {exc}")
        ollama_unloaded, ollama_errors = unload_all_ollama_models(except_model=model_key)
        unloaded.extend(ollama_unloaded)
        unload_errors.extend(ollama_errors)

    payload = {
        "model": model_key,
        "prompt": "",
        "stream": False,
        "keep_alive": f"{settings['keep_alive_minutes']}m",
        "options": {"num_ctx": effective_context_length},
    }
    response = ollama_api("/api/generate", method="POST", payload=payload, timeout=180)
    active = set_active_config("ollama", model_key, settings)
    return {
        "ok": True,
        "provider": "ollama",
        "model": model_key,
        "active": active,
        "requested_context_length": settings["context_length"],
        "effective_context_length": effective_context_length,
        "context_auto": context_length_is_auto(settings["context_length"]),
        "unloaded": unloaded,
        "unload_errors": unload_errors,
        "load_response": {"done": response.get("done"), "done_reason": response.get("done_reason")},
        **resource_info,
    }


def load_selected_model(payload):
    provider = str(payload.get("provider") or "")
    model = str(payload.get("model") or "")
    if not provider or not model:
        raise ValueError("provider and model are required")
    settings = clean_settings(payload.get("settings") or {})
    if provider == "lmstudio":
        result = load_lmstudio_model(model, settings)
    elif provider == "ollama":
        result = load_ollama_model(model, settings)
    else:
        raise ValueError(f"Unsupported provider: {provider}")
    reset_conversation()
    result["conversation_reset"] = True
    return result


def unload_active_model():
    config = get_active_config()
    provider = config["provider"]
    model = config["model"]
    if provider == "lmstudio":
        data = lmstudio_api("/api/v1/models", timeout=10)
        unloaded = []
        for item in data.get("models", []):
            if item.get("key") != model:
                continue
            for instance in item.get("loaded_instances") or []:
                instance_id = instance.get("id")
                if instance_id:
                    lmstudio_api("/api/v1/models/unload", method="POST", payload={"instance_id": instance_id}, timeout=30)
                    unloaded.append(instance_id)
        return {"ok": True, "unloaded": unloaded}
    if provider == "ollama":
        ollama_api("/api/generate", method="POST", payload={"model": model, "keep_alive": 0, "stream": False}, timeout=30)
        return {"ok": True, "unloaded": [model]}
    raise RuntimeError(f"Unknown active provider: {provider}")


class AgentHandler(BaseHTTPRequestHandler):
    server_version = "LocalLLMAgent/2.0"

    def log_message(self, format, *args):
        print("%s - %s" % (self.address_string(), format % args))

    def send_bytes(self, status, body, content_type, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, value, extra_headers=None):
        self.send_bytes(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", extra_headers)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def require_json_content_type(self):
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self.send_json(415, {"error": "Content-Type must be application/json"})
            return False
        return True

    def serve_static(self, filename, content_type):
        path = BASE_DIR / "static" / filename
        try:
            body = path.read_bytes()
        except OSError:
            self.send_json(404, {"error": "not found"})
            return
        self.send_bytes(200, body, content_type)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/":
            self.serve_static("index.html", "text/html; charset=utf-8")
        elif path == "/static/app.js":
            self.serve_static("app.js", "text/javascript; charset=utf-8")
        elif path == "/static/style.css":
            self.serve_static("style.css", "text/css; charset=utf-8")
        elif path == "/static/favicon.svg":
            self.serve_static("favicon.svg", "image/svg+xml")
        elif path == "/health":
            active = get_active_config()
            self.send_json(
                200,
                {
                    "ok": True,
                    "active": active,
                    "lm_studio_url": LM_STUDIO_URL,
                    "ollama_url": OLLAMA_URL,
                    "lmstudio_token_configured": not token_is_missing(),
                    "tools": sorted(enabled_tool_names()),
                },
            )
        elif path == "/api/agent/capabilities":
            self.send_json(200, capability_payload())
        elif path == "/api/agent/workspace":
            try:
                self.send_json(200, workspace_payload())
            except Exception as exc:
                self.send_json(500, {"error": f"{type(exc).__name__}: {exc}"})
        elif path == "/api/agent/debug":
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                limit = int((query.get("limit") or ["200"])[0])
            except ValueError:
                limit = 200
            self.send_json(200, debug_payload(limit=limit))
        elif path == "/api/models/scan":
            try:
                self.send_json(200, scan_providers())
            except Exception as exc:
                self.send_json(500, {"error": f"{type(exc).__name__}: {exc}"})
        elif path == "/api/readme":
            try:
                content = (BASE_DIR / "README.md").read_text(encoding="utf-8")
                self.send_json(200, {"path": str(BASE_DIR / "README.md"), "content": content})
            except Exception as exc:
                self.send_json(500, {"error": f"{type(exc).__name__}: {exc}"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/reset":
            reset_conversation()
            self.send_json(200, {"ok": True})
            return
        if not self.require_json_content_type():
            return
        try:
            data = self.read_json_body()
            if path == "/chat":
                message = str(data.get("message", "")).strip()
                if not message:
                    self.send_json(400, {"error": "message is required"})
                    return
                active = get_active_config()
                if active["provider"] == "lmstudio" and token_is_missing():
                    error = "LM_API_TOKEN is missing. Paste your LM Studio API token into .env and restart this app."
                    record_workflow_event("workflow_rejected", {"user_prompt": message, "error": error})
                    self.send_json(400, {"error": error})
                    return
                result = run_agent(message)
                self.send_json(200, result)
            elif path == "/api/agent/workspace":
                if not data.get("path"):
                    self.send_json(400, {"error": "workspace path is required"})
                    return
                set_workspace(data.get("path"))
                sync_conversation_system_prompt()
                self.send_json(200, workspace_payload())
            elif path == "/api/agent/debug":
                self.send_json(200, set_debug_logging(data.get("enabled")))
            elif path == "/api/agent/debug/clear":
                self.send_json(200, clear_debug_log())
            elif path == "/api/agent/capabilities":
                preset = str(data.get("preset") or "")
                raw_capabilities = data.get("capabilities")
                if preset:
                    if preset not in CAPABILITY_PRESETS:
                        self.send_json(400, {"error": f"Unknown capability preset: {preset}"})
                        return
                    raw_capabilities = CAPABILITY_PRESETS[preset]
                if not isinstance(raw_capabilities, dict):
                    self.send_json(400, {"error": "capabilities object or preset is required"})
                    return
                set_agent_capabilities(clean_agent_capabilities(raw_capabilities))
                sync_conversation_system_prompt()
                self.send_json(200, capability_payload())
            elif path == "/api/model/load":
                self.send_json(200, load_selected_model(data))
            elif path == "/api/model/unload":
                self.send_json(200, unload_active_model())
            elif path == "/api/providers/ollama/start":
                self.send_json(200, start_ollama())
            elif path == "/api/providers/huggingface/import":
                self.send_json(200, import_huggingface_model(data))
            elif path == "/api/server/stop":
                self.send_json(200, {"ok": True, "stopping": True})
                shutdown_timer = threading.Timer(0.35, self.server.shutdown)
                shutdown_timer.daemon = True
                shutdown_timer.start()
            else:
                self.send_json(404, {"error": "not found"})
        except Exception as exc:
            self.send_json(500, {"error": f"{type(exc).__name__}: {exc}"})


def main():
    server = ThreadingHTTPServer((AGENT_HOST, AGENT_PORT), AgentHandler)
    active = get_active_config()
    print(f"Local LLM agent running at http://{AGENT_HOST}:{AGENT_PORT}")
    print(f"Active model: {active['provider']} / {active['model']}")
    if active["provider"] == "lmstudio" and token_is_missing():
        print("LM_API_TOKEN is missing. Paste it into .env and restart this app.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
