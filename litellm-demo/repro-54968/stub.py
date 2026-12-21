# Adapted from https://github.com/BerriAI/litellm/issues/54968.
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

hits = {}


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        name = self.path.split("/")[1]
        hits[name] = hits.get(name, 0) + 1
        print(name, "request", hits[name], flush=True)

        if name == "fail":
            body = {"error": {"message": "unavailable", "type": "server_error"}}
            status = 503
        else:
            body = {
                "id": "c1",
                "object": "chat.completion",
                "created": 1,
                "model": "second",
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": "ok"},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            status = 200

        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    print("Repro providers listening on http://127.0.0.1:8765", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Stub).serve_forever()
