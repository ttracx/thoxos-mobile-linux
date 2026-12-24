# SPDX-License-Identifier: MIT
"""Synchronous client for the phone's omamobile-ai supervisor. Run off the UI thread."""

from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import re
import socket
import stat
from threading import Timer


MODEL_DIR = Path("/usr/share/omamobile-ai/models")
LLAMA_BIN = Path("/usr/bin/llama-server")
_PROBE_TIMEOUT = 4
_CHAT_TIMEOUT = 240  # Supervisor allows 120 seconds for a cold load.
_MAX_RESPONSE = 256 * 1024
_MAX_REQUEST = 64 * 1024
_BAD_REPLY = "Unexpected local AI response. Check the on-device service."
_UNAVAILABLE = "Check that a local model is installed and omamobile-ai is running."
_TIMEOUT = "Local AI timed out. Try again or shorten the message."


class LocalAIError(Exception):
    """A short, display-safe error. Never echo a prompt or a server response."""


def _interrupt(sock):
    # A socket timeout alone permits an endless trickle of bytes.
    with suppress(OSError):
        sock.shutdown(socket.SHUT_RDWR)


def _check_model(path, model_dir):
    # /props is untrusted. Only inspect regular files in the provisioned directory.
    if not isinstance(path, str) or Path(path).parent != model_dir or not path.endswith(".gguf"):
        raise LocalAIError("Check the installed GGUF model location.")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            if stat.S_ISREG(info.st_mode) and info.st_size > 24 and os.read(fd, 4) == b"GGUF":
                return
        finally:
            os.close(fd)
    except (OSError, ValueError):
        pass
    raise LocalAIError("Install a readable GGUF model on this phone.")


def _read_json(response):
    if response.status in (401, 403):
        raise LocalAIError("Access denied. Check local AI permissions.")
    if response.status in (502, 503):
        raise LocalAIError("Model unavailable. Check the GGUF file and free memory.")
    if response.status in (400, 413, 422):
        raise LocalAIError("Local AI rejected this request. Try a shorter conversation.")
    if response.status != 200 or response.headers.get_content_type() != "application/json":
        raise LocalAIError(_BAD_REPLY)
    expected = response.length
    if expected is not None and expected > _MAX_RESPONSE:
        raise LocalAIError(_BAD_REPLY)
    data = response.read(_MAX_RESPONSE + 1)
    if len(data) > _MAX_RESPONSE or (expected is not None and len(data) != expected):
        raise LocalAIError(_BAD_REPLY)
    parsed = json.loads(data.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise LocalAIError(_BAD_REPLY)
    return parsed


class LocalAI:
    def __init__(self, *, port=8080, model_dir=MODEL_DIR, llama_bin=LLAMA_BIN):
        # The app always uses the packaged supervisor's port. Tests use an
        # ephemeral loopback port. There is no configurable host or URL.
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid local port")
        self._port = port
        self._model_dir = Path(model_dir)
        self._llama_bin = Path(llama_bin)

    def _request(self, route, body=None):
        timeout = _PROBE_TIMEOUT if body is None else _CHAT_TIMEOUT
        # http.client connects directly and never follows redirects or proxy settings.
        with closing(HTTPConnection("127.0.0.1", self._port, timeout=timeout)) as conn:
            try:
                conn.connect()
                timer = Timer(timeout, _interrupt, args=(conn.sock,))
                timer.daemon = True
                timer.start()
                try:
                    if body is None:
                        conn.request("GET", route)
                    else:
                        conn.request("POST", route, body, {"Content-Type": "application/json"})
                    with conn.getresponse() as response:
                        return _read_json(response)
                finally:
                    timer.cancel()
            except TimeoutError:
                raise LocalAIError(_TIMEOUT) from None
            except OSError:
                raise LocalAIError(_UNAVAILABLE) from None
            except (HTTPException, ValueError, RecursionError, OverflowError):
                raise LocalAIError(_BAD_REPLY) from None

    def probe(self):
        """Report a configured model without loading weights or sending a prompt."""
        health = self._request("/health")
        model = health.get("model")
        if (health.get("status") != "ok" or type(health.get("model_loaded")) is not bool
                or not isinstance(model, str) or not re.fullmatch(r"[\w][\w.\-+/]{0,127}", model)):
            raise LocalAIError(_BAD_REPLY)
        catalog = self._request("/v1/models")
        entries = catalog.get("data")
        if (catalog.get("object") != "list" or not isinstance(entries, list) or len(entries) != 1
                or not isinstance(entries[0], dict) or entries[0].get("object") != "model"
                or entries[0].get("owned_by") != "omamobile" or entries[0].get("id") != model):
            raise LocalAIError("Check the model configured for omamobile-ai.")
        _check_model(self._request("/props").get("model_path"), self._model_dir)
        if not self._llama_bin.is_file() or not os.access(self._llama_bin, os.X_OK):
            raise LocalAIError("Install the omamobile-llama inference package.")
        return model

    def chat(self, model, messages):
        """Send only text from the active thread. A restart may have changed the model."""
        if not isinstance(messages, list) or not messages:
            raise LocalAIError("Enter a message to send.")
        clean = []
        for message in messages:
            if (not isinstance(message, dict) or message.get("role") not in ("system", "user", "assistant")
                    or not isinstance(message.get("content"), str) or not message["content"].strip()):
                raise LocalAIError("Check the message text and try again.")
            clean.append({"role": message["role"], "content": message["content"]})
        if not isinstance(model, str) or model != self.probe():
            raise LocalAIError("The local model changed. Check the model and try again.")
        try:
            body = json.dumps({"model": model, "messages": clean, "stream": False,
                               "max_tokens": 512}, ensure_ascii=False).encode("utf-8")
        except UnicodeError:
            raise LocalAIError("Check the message text and try again.") from None
        if len(body) > _MAX_REQUEST:
            raise LocalAIError("Shorten the message or start a new conversation.")
        reply = self._request("/v1/chat/completions", body)
        try:
            message = reply["choices"][0]["message"]
            text = message["content"]
            if message["role"] == "assistant" and isinstance(text, str) and text.strip():
                text.encode("utf-8")  # Reject unpaired surrogate escapes before handing off to Qt.
                # Some GGUF templates include an empty analysis block even
                # with reasoning disabled. Only render the final answer.
                text = text.rsplit("</think>", 1)[-1].strip()
                if text and "<think>" not in text:
                    return text
                raise LocalAIError("No final answer. Try a shorter message.")
        except (KeyError, IndexError, TypeError, UnicodeError):
            pass
        raise LocalAIError(_BAD_REPLY)
