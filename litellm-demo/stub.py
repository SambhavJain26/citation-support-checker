import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Stub(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Log the method, path and status without headers or request bodies.
        print(format % args, flush=True)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.respond()

    def do_GET(self):
        self.respond()

    def respond(self):
        failing_path = self.path.startswith("/fail/")
        status = 503 if failing_path else 404
        message = "demo provider unavailable" if failing_path else "unknown path"
        payload = json.dumps({"error": {"message": message}}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    print("Failing provider listening on http://127.0.0.1:8765/fail", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Stub).serve_forever()
