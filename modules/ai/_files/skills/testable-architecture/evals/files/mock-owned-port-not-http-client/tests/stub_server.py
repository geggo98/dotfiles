"""Local stand-in for the rates service, used by the integration tests.

Start: python tests/stub_server.py 8765   (takes a few seconds; we start it once per CI job)
It answers GET /v1/rates/{currency} with HTTP 200 and a fixed rate for USD, GBP and CHF,
and with HTTP 404 for any other currency. It has no switch for 503 or other faults.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

RATES = {"USD": 1.08, "GBP": 0.86, "CHF": 0.95}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        prefix = "/v1/rates/"
        currency = self.path[len(prefix):] if self.path.startswith(prefix) else None
        if currency not in RATES:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps({"rate": RATES[currency]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
