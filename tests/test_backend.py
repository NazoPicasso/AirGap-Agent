import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from airgap.models.openai_compat import OpenAICompatBackend


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert self.path == "/v1/chat/completions"
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for piece in ['{"fi', 'nal": "hi"}']:
                chunk = {"choices": [{"delta": {"content": piece}}]}
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            usage = {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 3}}
            self.wfile.write(f"data: {json.dumps(usage)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            payload = {"choices": [{"message": {"content": '{"final": "hi"}'}}],
                       "usage": {"prompt_tokens": 7, "completion_tokens": 3}}
            data = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/v1"
    srv.shutdown()


@pytest.mark.parametrize("stream", [True, False])
def test_backend_roundtrip(server, stream):
    b = OpenAICompatBackend(server, "m", stream=stream)
    c = b.generate([{"role": "user", "content": "x"}])
    assert c.text == '{"final": "hi"}'
    assert (c.prompt_tokens, c.completion_tokens) == (7, 3)
    assert (c.ttft_s is not None) == stream
