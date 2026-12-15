#!/usr/bin/env python3
"""Community Copilot server: static files + Nexus/Fireworks proxy.

The Nexus API key stays server-side. It is read from the NEXUS_API_KEY
(or FIREWORKS_API_KEY) environment variable, or from a local .env file
that is git-ignored and never committed. The browser only calls
POST /api/chat on this server; it never sees the key.

Run:
    NEXUS_API_KEY=... python3 server.py        # http://localhost:8000
    # or put NEXUS_API_KEY=... in .env next to this file, then:
    python3 server.py

Without a key the app still works: /api/chat returns 503 and the page
falls back to its offline extractive answers.
"""
import json
import os
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API_URL = "https://api.fireworks.ai/inference/v1/chat/completions"
MODEL = os.environ.get("NEXUS_MODEL", "auto")  # Nexus Auto router (Pro plan)


def load_key():
    key = os.environ.get("NEXUS_API_KEY") or os.environ.get("FIREWORKS_API_KEY")
    if key:
        return key.strip()
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line.startswith(("NEXUS_API_KEY=", "FIREWORKS_API_KEY=")):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/health":
            self._json(200, {"ok": True, "model": MODEL,
                             "key_configured": bool(load_key())})
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/chat":
            self._json(404, {"error": "not found"})
            return
        key = load_key()
        if not key:
            self._json(503, {"error": "Nexus API key not configured on server"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._json(400, {"error": "invalid JSON"})
            return
        question = str(req.get("question", ""))[:2000]
        context = str(req.get("context", ""))[:12000]
        if not question:
            self._json(400, {"error": "question required"})
            return
        payload = json.dumps({
            "model": MODEL,
            "messages": [
                {"role": "system",
                 "content": ("You are a Web3 community assistant. Answer only "
                             "from the project docs below. If the answer is "
                             "not in the docs, say so and suggest a moderator. "
                             "Keep it under 80 words.\n\nDOCS:\n" + context)},
                {"role": "user", "content": question},
            ],
            "temperature": 0.2,
            "max_tokens": 300,
        }).encode()
        upstream = urllib.request.Request(
            API_URL, data=payload, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key})
        try:
            with urllib.request.urlopen(upstream, timeout=60) as res:
                data = json.loads(res.read())
            text = data["choices"][0]["message"]["content"].strip()
            self._json(200, {"text": text, "model": data.get("model", MODEL),
                             "usage": data.get("usage")})
        except urllib.error.HTTPError as e:
            self._json(502, {"error": f"Nexus request failed: HTTP {e.code}"})
        except Exception as e:  # network, timeout, bad upstream body
            self._json(502, {"error": f"Nexus request failed: {type(e).__name__}"})

    def log_message(self, fmt, *args):  # keep logs free of request bodies/keys
        print("%s - %s" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"Community Copilot on http://localhost:{port} "
          f"(model={MODEL}, key_configured={bool(load_key())})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
