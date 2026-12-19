# Copyright (C) 2026 Local LLM Agent contributors
# SPDX-License-Identifier: GPL-3.0-or-later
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
        self.assertEqual(app.fallback_tool_calls('{"name":"shell","arguments":{"command":"ls"}}'), [])


class ParserTests(unittest.TestCase):
    def test_page_parser_removes_scripts_and_keeps_text_and_links(self):
        parser = app.PageParser()
        parser.feed('<html><body><h1>Title</h1><script>bad()</script><p>Hello <a href="/docs">docs</a></p></body></html>')
        text = parser.text()
        self.assertIn("Title", text)
        self.assertIn("Hello docs", text)
        self.assertNotIn("bad()", text)
        self.assertEqual(parser.links, ["/docs"])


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


class ServerStopTests(unittest.TestCase):
    def test_stop_endpoint_shuts_down_server(self):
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


if __name__ == "__main__":
    unittest.main()
