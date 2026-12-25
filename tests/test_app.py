# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
import copy
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app


class SettingsTests(unittest.TestCase):
    def test_positive_int_accepts_valid_integer(self):
        self.assertEqual(app.positive_int("42", "example"), 42)

    def test_positive_int_rejects_zero_negative_and_non_numeric(self):
        for value in [0, -1, "not-a-number", None]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    app.positive_int(value, "example")

    def test_adaptive_context_length_uses_model_size_tiers(self):
        gib = 1024**3
        self.assertEqual(app.recommended_context_length({"size_bytes": 1 * gib}), 65536)
        self.assertEqual(app.recommended_context_length({"size_bytes": 4 * gib}), 32768)
        self.assertEqual(app.recommended_context_length({"size_bytes": 6 * gib}), 16384)
        self.assertEqual(app.recommended_context_length({"size_bytes": 12 * gib}), 8192)
        self.assertEqual(
            app.recommended_context_length({"size_bytes": 4 * gib, "max_context_length": 8192}),
            8192,
        )

    def test_auto_context_length_resolves_but_manual_value_wins(self):
        small_model = {"size_bytes": 4 * 1024**3}
        self.assertEqual(app.resolve_context_length({"context_length": 0}, small_model), 32768)
        self.assertEqual(app.resolve_context_length({"context_length": 8192}, small_model), 8192)
        with self.assertRaises(ValueError):
            app.resolve_context_length({"context_length": -1}, small_model)

    def test_clean_settings_normalizes_types(self):
        cleaned = app.clean_settings(
            {
                "context_length": "8192",
                "max_tokens": "512",
                "temperature": "0.4",
                "parallel": "1",
                "eval_batch_size": "256",
                "num_experts": "0",
                "keep_alive_minutes": "15",
                "flash_attention": True,
                "offload_kv_cache_to_gpu": False,
                "unload_others": True,
            }
        )
        self.assertEqual(cleaned["context_length"], 8192)
        self.assertEqual(cleaned["max_tokens"], 512)
        self.assertEqual(cleaned["temperature"], 0.4)
        self.assertEqual(cleaned["num_experts"], 0)
        self.assertFalse(cleaned["offload_kv_cache_to_gpu"])

    def test_clean_settings_accepts_zero_as_adaptive_context(self):
        self.assertEqual(app.clean_settings({"context_length": "0"})["context_length"], 0)
        with self.assertRaises(ValueError):
            app.clean_settings({"context_length": -1})

    def test_legacy_default_context_migrates_to_adaptive(self):
        original_state_path = app.STATE_PATH
        try:
            with tempfile.TemporaryDirectory() as directory:
                app.STATE_PATH = Path(directory) / "state.json"
                app.STATE_PATH.write_text(
                    json.dumps({"provider": "ollama", "model": "qwen3.5:4b", "settings": {"context_length": 65536}}),
                    encoding="utf-8",
                )
                loaded = app.load_active_config()
                self.assertEqual(loaded["settings"]["context_length"], app.DEFAULT_SETTINGS["context_length"])
        finally:
            app.STATE_PATH = original_state_path

    def test_clean_settings_normalizes_think_values(self):
        self.assertFalse(app.clean_settings({"think": "off"})["think"])
        self.assertTrue(app.clean_settings({"think": "on"})["think"])
        self.assertIsNone(app.clean_settings({"think": "model"})["think"])
        self.assertEqual(app.clean_settings({"think": "low"})["think"], "low")
        with self.assertRaises(ValueError):
            app.clean_settings({"think": "definitely-invalid"})

    def test_ollama_chat_payload_controls_thinking(self):
        captured = []
        original_ollama_api = app.ollama_api

        def fake_ollama_api(path, method="GET", payload=None, timeout=60):
            captured.append(payload)
            return {"message": {"role": "assistant", "content": "ok"}}

        try:
            app.ollama_api = fake_ollama_api
            settings = copy.deepcopy(app.DEFAULT_SETTINGS)
            config = {"model": "qwen3.5:4b", "settings": settings}
            messages = [{"role": "user", "content": "hello"}]

            settings["think"] = False
            app.ollama_chat_request(messages, config)
            self.assertIs(captured[-1]["think"], False)

            settings["think"] = None
            app.ollama_chat_request(messages, config)
            self.assertNotIn("think", captured[-1])

            settings["think"] = "low"
            app.ollama_chat_request(messages, config)
            self.assertEqual(captured[-1]["think"], "low")
        finally:
            app.ollama_api = original_ollama_api

    def test_lmstudio_chat_payload_controls_reasoning_effort(self):
        captured = []
        original_http_json = app.http_json

        def fake_http_json(method, url, payload=None, headers=None, timeout=60):
            captured.append(payload)
            return {"choices": [{"message": {"role": "assistant", "content": "ok"}}]}

        try:
            app.http_json = fake_http_json
            settings = copy.deepcopy(app.DEFAULT_SETTINGS)
            config = {"model": "qwen/qwen3.5-9b", "settings": settings}
            messages = [{"role": "user", "content": "hello"}]

            settings["think"] = False
            app.lmstudio_chat_request(messages, config)
            self.assertEqual(captured[-1]["reasoning_effort"], "none")

            settings["think"] = True
            app.lmstudio_chat_request(messages, config)
            self.assertEqual(captured[-1]["reasoning_effort"], "medium")

            settings["think"] = "low"
            app.lmstudio_chat_request(messages, config)
            self.assertEqual(captured[-1]["reasoning_effort"], "low")

            settings["think"] = None
            app.lmstudio_chat_request(messages, config)
            self.assertNotIn("reasoning_effort", captured[-1])
        finally:
            app.http_json = original_http_json

    def test_resource_warnings_are_advisory_data(self):
        info = app.resource_warnings(
            {"size_bytes": 5 * 1024**3, "max_context_length": 1024},
            {
                "context_length": 4096,
                "max_tokens": 2048,
                "parallel": 1,
            },
            "lmstudio",
        )
        self.assertIn("warnings", info)
        self.assertIn("estimate", info)
        self.assertIn("system", info)
        self.assertGreater(info["estimate"]["total_estimate_bytes"], 5 * 1024**3)


class ToolCallTests(unittest.TestCase):
    def test_fallback_tool_call_accepts_plain_json(self):
        calls = app.fallback_tool_calls('{"name":"list_folder","arguments":{"path":"/tmp"}}')
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["function"]["name"], "list_folder")
        self.assertEqual(json.loads(calls[0]["function"]["arguments"]), {"path": "/tmp"})

    def test_fallback_tool_call_accepts_xml_wrapper(self):
        calls = app.fallback_tool_calls('<tool_call>{"name":"read_file","arguments":{"path":"/tmp/a.txt"}}</tool_call>')
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["function"]["name"], "read_file")

    def test_fallback_tool_call_ignores_unknown_tools(self):
        self.assertEqual(app.fallback_tool_calls('{"name":"definitely_not_a_tool","arguments":{}}'), [])

    def test_disabled_tool_is_not_accepted_by_fallback(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        try:
            with tempfile.TemporaryDirectory() as directory:
                app.STATE_PATH = Path(directory) / "state.json"
                app.set_agent_capabilities({"files": True, "web": False, "shell": False, "system": False})
                self.assertEqual(app.fallback_tool_calls('{"name":"run_shell_command","arguments":{"command":"ls"}}'), [])
                self.assertIn("disabled", app.execute_tool("run_shell_command", {"command": "ls"})["error"])
        finally:
            app.STATE_PATH = original_state_path
            app.set_agent_capabilities(original_config["agent_capabilities"])


class ParserTests(unittest.TestCase):
    def test_page_parser_removes_scripts_and_keeps_text_and_links(self):
        parser = app.PageParser()
        parser.feed('<html><body><h1>Title</h1><script>bad()</script><p>Hello <a href="/docs">docs</a></p></body></html>')
        text = parser.text()
        self.assertIn("Title", text)
        self.assertIn("Hello docs", text)
        self.assertNotIn("bad()", text)
        self.assertEqual(parser.links, ["/docs"])


class WorkspaceTests(unittest.TestCase):
    def test_set_active_config_returns_persisted_config(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        try:
            with tempfile.TemporaryDirectory() as directory:
                app.STATE_PATH = Path(directory) / "state.json"
                settings = copy.deepcopy(app.DEFAULT_SETTINGS)
                settings["context_length"] = 0
                returned = app.set_active_config("ollama", "qwen3.5:4b", settings)
                self.assertEqual(returned["provider"], "ollama")
                self.assertEqual(returned["model"], "qwen3.5:4b")
                self.assertEqual(returned["settings"]["context_length"], 0)
                saved = json.loads(app.STATE_PATH.read_text(encoding="utf-8"))
                self.assertEqual(saved["model"], "qwen3.5:4b")
        finally:
            app.STATE_PATH = original_state_path
            app.set_active_config(
                original_config["provider"],
                original_config["model"],
                original_config["settings"],
            )
            app.set_workspace(original_config.get("workspace") or app.DEFAULT_WORKSPACE)

    def use_temporary_workspace(self, directory):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        app.STATE_PATH = Path(directory) / "state.json"
        app.set_workspace(str(Path(directory) / "agent-work"))
        return original_config, original_state_path

    def restore_workspace(self, original_config, original_state_path):
        app.STATE_PATH = original_state_path
        app.set_active_config(
            original_config["provider"],
            original_config["model"],
            original_config["settings"],
        )
        app.set_workspace(original_config.get("workspace") or app.DEFAULT_WORKSPACE)

    def test_relative_file_paths_and_shell_default_to_workspace(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        try:
            with tempfile.TemporaryDirectory() as directory:
                self.use_temporary_workspace(directory)
                workspace = (Path(directory) / "agent-work").resolve()
                write_result = app.write_file("projects/pong/todo.md", "private task list\n")
                self.assertEqual(Path(write_result["path"]), workspace / "projects" / "pong" / "todo.md")
                self.assertEqual((workspace / "projects" / "pong" / "todo.md").read_text(), "private task list\n")
                shell_result = app.run_shell_command("pwd", timeout_seconds=5)
                self.assertEqual(Path(shell_result["cwd"]), workspace)
                self.assertEqual(Path(shell_result["stdout"].strip()), workspace)
        finally:
            self.restore_workspace(original_config, original_state_path)

    def test_workspace_setting_persists_in_active_state(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        try:
            with tempfile.TemporaryDirectory() as directory:
                state_path = Path(directory) / "state.json"
                app.STATE_PATH = state_path
                workspace = (Path(directory) / "new-project").resolve()
                app.set_workspace(str(workspace))
                saved = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(saved["workspace"], str(workspace.resolve()))
                self.assertTrue(workspace.is_dir())
                self.assertEqual(app.workspace_payload()["path"], str(workspace.resolve()))
        finally:
            self.restore_workspace(original_config, original_state_path)


class DebugWorkflowTests(unittest.TestCase):
    def test_debug_log_records_prompt_response_and_trace_events(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        original_log_path = app.DEBUG_LOG_PATH
        original_conversation = app.conversation
        original_chat_request = app.chat_request
        try:
            with tempfile.TemporaryDirectory() as directory:
                app.STATE_PATH = Path(directory) / "state.json"
                app.DEBUG_LOG_PATH = Path(directory) / "workflow.jsonl"
                app.conversation = [{"role": "system", "content": app.current_system_prompt()}]
                app.set_debug_logging(True)
                app.chat_request = lambda messages: {
                    "choices": [{"message": {"role": "assistant", "content": "debug reply"}, "finish_reason": "stop"}]
                }
                result = app.run_agent("log this prompt")
                self.assertTrue(result["trace_id"])
                events = [json.loads(line) for line in app.DEBUG_LOG_PATH.read_text(encoding="utf-8").splitlines()]
                names = [entry["event"] for entry in events]
                self.assertIn("debug_logging_enabled", names)
                self.assertIn("workflow_started", names)
                self.assertIn("model_request", names)
                self.assertIn("model_response", names)
                self.assertIn("workflow_finished", names)
                workflow_events = [entry for entry in events if entry.get("trace_id") == result["trace_id"]]
                self.assertEqual(workflow_events[0]["data"]["user_prompt"], "log this prompt")
                self.assertEqual(workflow_events[-1]["data"]["reply"], "debug reply")
                self.assertTrue(all(entry["timestamp"].endswith("Z") for entry in workflow_events))
                self.assertEqual(
                    [entry["sequence"] for entry in workflow_events],
                    sorted(entry["sequence"] for entry in workflow_events),
                )
                saved = json.loads(app.STATE_PATH.read_text(encoding="utf-8"))
                self.assertTrue(saved["debug_logging"])
        finally:
            app.STATE_PATH = original_state_path
            app.DEBUG_LOG_PATH = original_log_path
            app.conversation = original_conversation
            app.chat_request = original_chat_request
            app.set_active_config(
                original_config["provider"],
                original_config["model"],
                original_config["settings"],
            )
            app.set_workspace(original_config.get("workspace") or app.DEFAULT_WORKSPACE)
            app.set_debug_logging(bool(original_config.get("debug_logging")))

    def test_xcode_request_gets_environment_preflight_before_model_reply(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        original_log_path = app.DEBUG_LOG_PATH
        original_conversation = app.conversation
        original_chat_request = app.chat_request
        original_execute_tool = app.execute_tool
        captured_messages = []
        try:
            with tempfile.TemporaryDirectory() as directory:
                app.STATE_PATH = Path(directory) / "state.json"
                app.DEBUG_LOG_PATH = Path(directory) / "workflow.jsonl"
                app.conversation = [{"role": "system", "content": app.current_system_prompt()}]
                app.execute_tool = lambda name, arguments: {
                    "command": arguments["command"],
                    "cwd": "/tmp/workspace",
                    "stdout": "Xcode 27.3\nBuild version 27C47\n",
                    "stderr": "",
                    "exit_code": 0,
                    "timed_out": False,
                }

                def fake_chat(messages):
                    captured_messages.extend(copy.deepcopy(messages))
                    return {"choices": [{"message": {"role": "assistant", "content": "Xcode is installed"}, "finish_reason": "stop"}]}

                app.chat_request = fake_chat
                result = app.run_agent("Please code an iOS app in Xcode")
                self.assertEqual(result["activity"][0]["round"], 0)
                self.assertEqual(result["activity"][0]["tool"], "run_shell_command")
                self.assertIn("Xcode 27.3", captured_messages[-1]["content"])
        finally:
            app.STATE_PATH = original_state_path
            app.DEBUG_LOG_PATH = original_log_path
            app.conversation = original_conversation
            app.chat_request = original_chat_request
            app.execute_tool = original_execute_tool
            app.set_active_config(
                original_config["provider"],
                original_config["model"],
                original_config["settings"],
            )
            app.set_workspace(original_config.get("workspace") or app.DEFAULT_WORKSPACE)
            app.set_debug_logging(bool(original_config.get("debug_logging")))

    def test_debug_clear_recreates_empty_trace_log(self):
        original_config = app.get_active_config()
        original_state_path = app.STATE_PATH
        original_log_path = app.DEBUG_LOG_PATH
        try:
            with tempfile.TemporaryDirectory() as directory:
                app.STATE_PATH = Path(directory) / "state.json"
                app.DEBUG_LOG_PATH = Path(directory) / "workflow.jsonl"
                app.DEBUG_LOG_PATH.write_text('{"event":"old"}\n', encoding="utf-8")
                payload = app.clear_debug_log()
                self.assertEqual(payload["entry_count"], 1)
                self.assertEqual(payload["entries"][0]["event"], "debug_log_cleared")
        finally:
            app.STATE_PATH = original_state_path
            app.DEBUG_LOG_PATH = original_log_path
            app.set_active_config(
                original_config["provider"],
                original_config["model"],
                original_config["settings"],
            )
            app.set_workspace(original_config.get("workspace") or app.DEFAULT_WORKSPACE)
            app.set_debug_logging(bool(original_config.get("debug_logging")))


class FileToolTests(unittest.TestCase):
    def test_write_read_and_list_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "note.md"
            write_result = app.write_file(str(path), "# Hello\n")
            self.assertEqual(write_result["written_characters"], 8)
            read_result = app.read_file(str(path))
            self.assertEqual(read_result["content"], "# Hello\n")
            list_result = app.list_folder(directory)
            self.assertIn("note.md", [entry["name"] for entry in list_result["entries"]])

    def test_create_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "a" / "b"
            result = app.create_folder(str(target))
            self.assertTrue(target.is_dir())
            self.assertTrue(result["created"])

    def test_markdown_preview_for_written_markdown(self):
        preview = app.markdown_preview_for_tool(
            "write_file",
            {"path": "/tmp/example.md", "content": "# Title\n"},
            {"path": "/tmp/example.md"},
        )
        self.assertEqual(preview["path"], "/tmp/example.md")
        self.assertEqual(preview["content"], "# Title\n")
        self.assertFalse(preview["truncated"])

    def test_no_markdown_preview_for_non_markdown(self):
        preview = app.markdown_preview_for_tool(
            "write_file",
            {"path": "/tmp/example.txt", "content": "plain"},
            {"path": "/tmp/example.txt"},
        )
        self.assertIsNone(preview)

    def test_edit_file_replaces_unique_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "code.py"
            path.write_text("before\nold value\nafter\n", encoding="utf-8")
            result = app.edit_file(str(path), "old value", "new value")
            self.assertEqual(result["replacements"], 1)
            self.assertEqual(path.read_text(encoding="utf-8"), "before\nnew value\nafter\n")

    def test_find_and_search_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one.py").write_text("needle = 1\n", encoding="utf-8")
            (root / "two.txt").write_text("hay\n", encoding="utf-8")
            found = app.find_files(directory, "*.py")
            self.assertEqual(len(found["matches"]), 1)
            searched = app.search_files(directory, "needle", "*.py")
            self.assertEqual(searched["count"], 1)
            self.assertEqual(searched["matches"][0]["line"], 1)

    def test_copy_and_move_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.txt"
            copied = root / "copied.txt"
            moved = root / "moved.txt"
            source.write_text("content", encoding="utf-8")
            copy_result = app.copy_path(str(source), str(copied))
            self.assertTrue(copy_result["copied"])
            self.assertEqual(copied.read_text(encoding="utf-8"), "content")
            move_result = app.move_path(str(copied), str(moved))
            self.assertTrue(move_result["moved"])
            self.assertFalse(copied.exists())
            self.assertEqual(moved.read_text(encoding="utf-8"), "content")

    def test_run_shell_command_captures_output(self):
        with tempfile.TemporaryDirectory() as directory:
            result = app.run_shell_command("printf 'agent-test'", cwd=directory, timeout_seconds=5)
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["stdout"], "agent-test")
        self.assertFalse(result["timed_out"])

    def test_background_shell_command_reports_output_and_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "job.log"
            started = app.start_background_command("printf 'background-test'", cwd=directory, output_path=str(output))
            self.assertTrue(started["started"])
            job = app.background_jobs[started["job_id"]]["process"]
            job.wait(timeout=5)
            checked = app.check_background_command(started["job_id"])
            self.assertFalse(checked["running"])
            self.assertEqual(checked["exit_code"], 0)
            self.assertIn("background-test", checked["output"])

    def test_capability_presets_expose_expected_groups(self):
        self.assertTrue(app.CAPABILITY_PRESETS["maximum"]["shell"])
        self.assertFalse(app.CAPABILITY_PRESETS["files_web"]["shell"])
        payload = app.capability_payload()
        self.assertIn("run_shell_command", app.TOOL_FUNCTIONS)
        self.assertIn("groups", payload)
        self.assertIn("presets", payload)


class ServerStopTests(unittest.TestCase):
    def test_stop_endpoint_shuts_down_server_without_login(self):
        original_log_message = app.AgentHandler.log_message
        app.AgentHandler.log_message = lambda *args: None
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.AgentHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        try:
            thread.start()
            port = server.server_address[1]
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/server/stop",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                result = json.loads(response.read().decode("utf-8"))
            self.assertTrue(result["ok"])
            self.assertTrue(result["stopping"])
            thread.join(timeout=4)
            self.assertFalse(thread.is_alive())
        finally:
            app.AgentHandler.log_message = original_log_message
            server.server_close()


class UtilityTests(unittest.TestCase):
    def test_format_bytes(self):
        self.assertEqual(app.format_bytes(0), "0 B")
        self.assertEqual(app.format_bytes(1024), "1.0 KB")
        self.assertEqual(app.format_bytes(5 * 1024**3), "5.0 GB")
        self.assertEqual(app.format_bytes(None), "unknown")

    def test_content_to_text_handles_openai_content_parts(self):
        content = [{"type": "text", "text": "hello"}, {"type": "text", "text": " world"}]
        self.assertEqual(app.content_to_text(content), "hello world")

    def test_message_thinking_text_reads_provider_reasoning_fields(self):
        self.assertEqual(app.message_thinking_text({"thinking": "ollama reasoning"}), "ollama reasoning")
        self.assertEqual(app.message_thinking_text({"reasoning_content": "lmstudio reasoning"}), "lmstudio reasoning")
        self.assertEqual(app.message_thinking_text({"reasoning": {"text": "structured"}}), '{"text": "structured"}')
        self.assertEqual(app.message_thinking_text({"content": "plain"}), "")

    def test_provider_response_metadata_extracts_token_counts_without_messages(self):
        completion = {
            "choices": [],
            "raw_provider_response": {
                "model": "qwen3.5:4b",
                "done_reason": "stop",
                "prompt_eval_count": 100,
                "eval_count": 20,
                "message": {"content": "not metadata"},
            },
        }
        metadata = app.provider_response_metadata(completion)
        self.assertEqual(metadata["model"], "qwen3.5:4b")
        self.assertEqual(metadata["done_reason"], "stop")
        self.assertEqual(metadata["prompt_eval_count"], 100)
        self.assertEqual(metadata["eval_count"], 20)
        self.assertNotIn("message", metadata)


if __name__ == "__main__":
    unittest.main()
