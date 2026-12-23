"""Runs the real client against a local fake server. Nothing leaves this machine."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from glossa import gemini
from glossa.gemini import MODELS, SPARE, Gemini


def answer(text, reason="STOP"):
    return 200, {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": reason}]}


BAD_KEY = 400, {"error": {"message": "API key not valid.", "details": [{"reason": "API_KEY_INVALID"}]}}
BUSY = 503, {"error": {"message": "overloaded"}}
QUOTA = 429, {"error": {"details": [{"retryDelay": "42s"}]}}


@pytest.fixture(autouse=True)
def short_waits(monkeypatch):
    monkeypatch.setattr(gemini, "BACKUP_AFTER", {"fast": 0.2, "smart": 0.2})
    monkeypatch.setattr(gemini, "NEXT_AFTER", 0.2)
    monkeypatch.setattr(gemini, "RETRY_PAUSE", 0.05)


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            model = self.path.split("/")[-1].split(":")[0]
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            httpd.requests.append((model, self.headers["x-goog-api-key"], body, self.path))
            reply = httpd.replies.get(model, BUSY)
            status, data = reply() if callable(reply) else reply
            payload = json.dumps(data).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except OSError:
                pass

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    httpd.requests, httpd.replies = [], {}
    threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()
    yield httpd
    httpd.shutdown()


@pytest.fixture
def client(server):
    return Gemini(lambda: "test-key", f"http://127.0.0.1:{server.server_port}/models")


def models_called(server):
    return [r[0] for r in server.requests]


def test_answer(server, client):
    server.replies[MODELS["fast"]] = answer(" Hi! ")
    assert client.ask("system", "Привет") == ("Hi!", None)
    model, key, body, path = server.requests[0]
    assert key == "test-key" and "test-key" not in path  # the key goes in a header, not in the URL
    assert body["contents"][0]["parts"][0]["text"] == "Привет"
    assert "generationConfig" not in body


def test_smart_model_asks_for_minimal_thinking(server, client):
    server.replies[MODELS["smart"]] = answer("Hi")
    client.ask("system", "Привет", "smart")
    assert server.requests[0][2]["generationConfig"] == {"thinkingConfig": {"thinkingLevel": "MINIMAL"}}


def test_no_key_sends_nothing(server):
    text, error = Gemini(lambda: "", f"http://127.0.0.1:{server.server_port}").ask("system", "text")
    assert text is None and "Settings" in error
    assert server.requests == []


def test_bad_key_is_not_retried(server, client):
    server.replies = {m: BAD_KEY for m in (*MODELS.values(), SPARE)}
    text, error = client.ask("system", "text")
    assert text is None and "did not accept the API key" in error
    assert len(server.requests) == 1


def test_overloaded_model_is_replaced_and_rests(server, client):
    server.replies = {MODELS["fast"]: BUSY, MODELS["smart"]: answer("Hi")}
    assert client.ask("system", "text") == ("Hi", None)
    server.requests.clear()
    assert client.ask("system", "text") == ("Hi", None)
    assert models_called(server) == [MODELS["smart"]]


def test_slow_model_is_raced(server, client):
    def slow():
        time.sleep(1.5)
        return answer("late")
    server.replies = {MODELS["fast"]: slow, MODELS["smart"]: answer("quick")}
    started = time.time()
    assert client.ask("system", "text") == ("quick", None)
    assert time.time() - started < 1


def test_quota(server, client):
    server.replies = {m: QUOTA for m in (*MODELS.values(), SPARE)}
    text, error = client.ask("system", "text")
    assert text is None and "quota" in error
    assert len(server.requests) == 3  # one try per model, no hammering
    assert 35 < client.resting[MODELS["fast"]] - time.time() <= 42


def test_blocked_text(server, client):
    server.replies[MODELS["fast"]] = 200, {"promptFeedback": {"blockReason": "SAFETY"}}
    assert client.ask("system", "text") == (None, "Gemini declined to process this text.")


def test_cut_answer_is_not_shown_as_complete(server, client):
    server.replies = {m: answer("half of", "MAX_TOKENS") for m in (*MODELS.values(), SPARE)}
    text, error = client.ask("system", "text")
    assert text is None and "incomplete" in error


def test_no_connection():
    text, error = Gemini(lambda: "k", "http://127.0.0.1:9").ask("system", "text")
    assert text is None and "Can't reach Gemini" in error
