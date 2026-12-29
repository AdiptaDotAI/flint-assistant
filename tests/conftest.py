import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from flint.agent import LLMConfig


CUT_OFF = object()


def say(text):
    """A streamed text reply, split into small pieces."""
    return [{"content": text[i : i + 7]} for i in range(0, len(text), 7)]


def call(*calls):
    """A streamed request for tool calls, given as (name, args) pairs. Gemini gives them all index 0."""
    return [
        {"tool_calls": [{
            "index": 0, "id": f"c{i}", "type": "function",
            "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args)},
            "extra_content": {"google": {"thought_signature": f"sig{i}"}},
        }]}
        for i, (name, args) in enumerate(calls)
    ]


@pytest.fixture(autouse=True)
def chats_kept_apart(monkeypatch, tmp_path):
    """Tests must never touch the real saved chats."""
    monkeypatch.setattr("flint.chats.DB_PATH", tmp_path / "chats.db")
    monkeypatch.setattr("flint.chats._spare", None)
    monkeypatch.setattr("flint.agent._resting", {})


@pytest.fixture
def llm(monkeypatch):
    """A local stand-in for the model. Queue replies as say(...), call(...), a string or an HTTP error code."""
    for pace in ("WORD_S", "STEP_S", "CHART_S"):
        monkeypatch.setattr(f"flint.styles.{pace}", 0)
    replies, requests = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            reply = replies.pop(0)
            if isinstance(reply, int):
                self.send_response(reply)
                self.end_headers()
                return
            if isinstance(reply, str):  # A reply sent in one piece.
                body = json.dumps({"id": "x", "object": "chat.completion", "created": 0, "model": "fake", "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            # A reply ending in CUT_OFF stops without a finish reason, as Gemini's sometimes do.
            ends = [] if reply and reply[-1] is CUT_OFF else [{}]
            for delta in [d for d in reply if d is not CUT_OFF] + ends:
                chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake",
                         "choices": [{"index": 0, "delta": delta, "finish_reason": None if delta else "stop"}]}
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config = LLMConfig("k", f"http://127.0.0.1:{server.server_port}/v1", ("first", "second"), "Fake")
    yield SimpleNamespace(replies=replies, requests=requests, config=config)
    server.shutdown()
    server.server_close()
