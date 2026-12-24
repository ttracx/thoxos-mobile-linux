# SPDX-License-Identifier: MIT
"""Offline protocol checks using an ephemeral loopback server and synthetic data."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Thread
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import local_ai
from local_ai import LocalAI, LocalAIError


MODEL = "ThoxAssist-0.8B"
CHAT = "/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Check • ✓"}]


class Supervisor(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.calls.append((self.command, self.path, self.headers, body))
        status, headers, data = self.server.responses.get(self.path, (404, {}, {}))
        if callable(data):
            data = data()
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        with_headers = {"Content-Type": "application/json", "Content-Length": str(len(data))}
        with_headers.update(headers)
        if with_headers.get("Transfer-Encoding") == "chunked":
            self.protocol_version = "HTTP/1.1"
            del with_headers["Content-Length"]
            with_headers["Connection"] = "close"
            chunks = (data[i:i + 4096] for i in range(0, len(data), 4096))
            data = b"".join(b"%x\r\n%s\r\n" % (len(chunk), chunk)
                            for chunk in chunks) + b"0\r\n\r\n"
        try:
            self.send_response(status)
            for key, value in with_headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass  # The client deliberately cuts off stalls and large responses.

    do_POST = do_GET


class LocalAITest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.weights = self.directory / "ThoxAssist-0.8B-Q4_K_M.gguf"
        self.weights.write_bytes(b"GGUF" + bytes(40))
        self.binary = self.directory / "llama-server"
        self.binary.touch(mode=0o755)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Supervisor)
        self.addCleanup(self.server.server_close)
        self.server.calls = []
        self.server.responses = {
            "/health": (200, {}, {"status": "ok", "model": MODEL, "model_loaded": False}),
            "/v1/models": (200, {}, {"object": "list", "data": [
                {"id": MODEL, "object": "model", "owned_by": "omamobile"}
            ]}),
            "/props": (200, {}, {"model_path": str(self.weights)}),
            CHAT: (200, {}, {"choices": [{"message": {"role": "assistant", "content": "Ready."}}]}),
        }
        thread = Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.client = LocalAI(port=self.server.server_port, model_dir=self.directory,
                              llama_bin=self.binary)

    def test_cold_and_warm_probe_are_read_only(self):
        for loaded in (False, True):
            self.server.responses["/health"][2]["model_loaded"] = loaded
            self.assertEqual(self.client.probe(), MODEL)
        self.assertEqual([(method, path) for method, path, _, _ in self.server.calls],
                         [("GET", "/health"), ("GET", "/v1/models"), ("GET", "/props")] * 2)

    def test_chat_avoids_proxies_and_sends_only_text(self):
        with patch.dict(os.environ, {"http_proxy": "http://127.0.0.1:1",
                                     "HTTP_PROXY": "http://127.0.0.1:1",
                                     "NO_PROXY": "", "no_proxy": ""}):
            self.assertEqual(self.client.chat(MODEL, [dict(MESSAGES[0], extra="discard")]), "Ready.")
        method, path, headers, data = self.server.calls[-1]
        self.assertEqual((method, path), ("POST", CHAT))
        self.assertEqual(headers["Host"], f"127.0.0.1:{self.server.server_port}")
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(json.loads(data), {"model": MODEL, "messages": MESSAGES,
                                            "stream": False, "max_tokens": 512})

    def test_chunked_supervisor_proxy_is_bounded(self):
        # The Rust proxy forwards a byte stream even for a non-streaming POST.
        self.server.responses[CHAT][1]["Transfer-Encoding"] = "chunked"
        self.assertEqual(self.client.chat(MODEL, MESSAGES), "Ready.")
        self.server.responses[CHAT][2]["choices"][0]["message"]["content"] = "x" * 300_000
        with self.assertRaises(LocalAIError):
            self.client.chat(MODEL, MESSAGES)

    def test_only_final_text_reaches_the_window(self):
        msg = self.server.responses[CHAT][2]["choices"][0]["message"]
        msg["content"] = "<think>fixture</think>  Answer."
        self.assertEqual(self.client.chat(MODEL, MESSAGES), "Answer.")
        msg["content"] = "<think>incomplete"
        with self.assertRaises(LocalAIError):
            self.client.chat(MODEL, MESSAGES)

    def test_no_post_if_model_changes(self):
        with self.assertRaisesRegex(LocalAIError, "changed"):
            self.client.chat("Previous", MESSAGES)
        self.assertFalse(any(call[0] == "POST" for call in self.server.calls))

    def test_rejects_other_servers_and_invalid_catalogs(self):
        for route, data in (("/health", {"status": "ok"}), ("/v1/models", {"data": []}),
                            ("/v1/models", {"object": "list", "data": [{"id": "other"}]}),
                            ("/props", {"model_path": "/tmp/elsewhere.gguf"})):
            with self.subTest(route=route), patch.dict(self.server.responses, {route: (200, {}, data)}):
                with self.assertRaises(LocalAIError):
                    self.client.chat(MODEL, MESSAGES)
        self.server.responses["/v1/models"][2]["data"][0]["owned_by"] = "unknown"
        with self.assertRaises(LocalAIError):
            self.client.probe()
        self.assertFalse(any(call[0] == "POST" for call in self.server.calls))

    def test_missing_backend_or_weights(self):
        self.binary.chmod(0o644)
        with self.assertRaisesRegex(LocalAIError, "omamobile-llama"):
            self.client.probe()
        self.binary.chmod(0o755)
        self.weights.write_bytes(b"not a model" + bytes(40))
        with self.assertRaisesRegex(LocalAIError, "GGUF"):
            self.client.probe()
        self.weights.unlink()
        with self.assertRaisesRegex(LocalAIError, "GGUF"):
            self.client.probe()
        target = self.directory / "other.gguf"
        target.write_bytes(b"GGUF" + bytes(40))
        self.weights.symlink_to(target)
        with self.assertRaisesRegex(LocalAIError, "GGUF"):
            self.client.probe()

    def test_rejects_redirects_on_read_and_write(self):
        redirect = (307, {"Location": f"http://127.0.0.1:{self.server.server_port}/wrong"}, b"")
        for route in ("/health", CHAT):
            with patch.dict(self.server.responses, {route: redirect}):
                with self.assertRaises(LocalAIError):
                    self.client.chat(MODEL, MESSAGES)
                self.assertEqual(self.server.calls[-1][1], route)

    def test_unauthorized_and_backend_failures_do_not_echo_responses(self):
        for route, code in (("/v1/models", 401), (CHAT, 400), (CHAT, 503), (CHAT, 502)):
            with patch.dict(self.server.responses, {route: (code, {}, b"private text")}):
                with self.assertRaises(LocalAIError) as exc:
                    self.client.chat(MODEL, MESSAGES)
                self.assertNotIn("private text", str(exc.exception))

    def test_invalid_and_oversized_replies(self):
        cases = [
            ({}, b"[]"), ({}, b"{"), ({}, b"\xff"), ({}, {"choices": []}),
            ({}, {"choices": [{"message": {"role": "assistant", "content": " "}}]}),
            ({}, {"choices": [{"message": {"role": "user", "content": "echo"}}]}),
            ({}, {"choices": [{"message": {"role": "assistant", "content": "\ud800"}}]}),
            ({"Content-Type": "text/html"}, self.server.responses[CHAT][2]),
            ({"Content-Length": "1000"}, self.server.responses[CHAT][2]),
            ({}, {"choices": [{"message": {"role": "assistant", "content": "x" * 300_000}}]}),
        ]
        for headers, data in cases:
            with patch.dict(self.server.responses, {CHAT: (200, headers, data)}):
                with self.assertRaises(LocalAIError):
                    self.client.chat(MODEL, MESSAGES)

    def test_invalid_or_oversized_messages_never_post(self):
        for messages in ([], [{"role": "user", "content": ""}], [{"role": "tool", "content": "x"}],
                         [{"role": "user", "content": "x" * 70_000}]):
            with self.assertRaises(LocalAIError):
                self.client.chat(MODEL, messages)
        self.assertFalse(any(call[0] == "POST" for call in self.server.calls))

    def test_probe_times_out_on_stalled_service(self):
        def stall():
            time.sleep(0.35)
            return {}
        self.server.responses["/health"] = (200, {}, stall)
        with patch.object(local_ai, "_PROBE_TIMEOUT", 0.05):
            with self.assertRaises(LocalAIError):
                self.client.probe()

    def test_refused_connection(self):
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaisesRegex(LocalAIError, "omamobile-ai"):
            self.client.probe()


if __name__ == "__main__":
    unittest.main()
