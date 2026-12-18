import json
from http.server import BaseHTTPRequestHandler

from checker import evaluate


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 24000:
                raise ValueError("Send up to 24 KB of text.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            report = evaluate(data.get("reference"), data.get("answer"))
            status = 200
        except (ValueError, RecursionError) as exc:
            report = {"error": str(exc)}
            status = 400
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(report).encode())
