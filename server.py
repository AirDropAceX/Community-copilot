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

Stellar Rewards (testnet only): POST /api/rewards and
GET /api/rewards/leaderboard call stellar/reward-cli.mjs (Stellar JS
SDK, claimable balances). The moderator secret comes from
STELLAR_MODERATOR_SECRET in the environment or git-ignored .env and
never reaches the browser.
"""
import json
import os
import subprocess
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API_URL = "https://api.fireworks.ai/inference/v1/chat/completions"
MODEL = os.environ.get("NEXUS_MODEL", "auto")  # Nexus Auto router (Pro plan)


def load_env(name):
    val = os.environ.get(name)
    if val:
        return val.strip()
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def load_key():
    return load_env("NEXUS_API_KEY") or load_env("FIREWORKS_API_KEY")


def run_stellar_cli(args):
    """Run stellar/reward-cli.mjs. Secret travels via environment only,
    never as an argument, and is never logged."""
    secret = load_env("STELLAR_MODERATOR_SECRET")
    if not secret:
        return 503, {"ok": False, "error": "STELLAR_MODERATOR_SECRET is not configured on the server. "
                     "Create a testnet account, fund it at friendbot.stellar.org, and put its secret in .env (see .env.example)."}
    env = dict(os.environ, STELLAR_MODERATOR_SECRET=secret)
    try:
        proc = subprocess.run(
            ["node", str(ROOT / "stellar" / "reward-cli.mjs")] + args,
            capture_output=True, text=True, timeout=240, env=env, cwd=str(ROOT / "stellar"))
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        return (200 if out.get("ok") else 502), out
    except FileNotFoundError:
        return 503, {"ok": False, "error": "Node.js not found. Install Node 18+ and run: cd stellar && npm install"}
    except Exception as e:
        return 502, {"ok": False, "error": f"Stellar reward failed: {type(e).__name__}"}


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
        if self.path == "/api/rewards/leaderboard":
            status, payload = run_stellar_cli(["leaderboard"])
            self._json(status, payload)
            return
        if self.path == "/api/health":
            self._json(200, {"ok": True, "model": MODEL,
                             "key_configured": bool(load_key())})
            return
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/rewards":
            try:
                length = int(self.headers.get("Content-Length", 0))
                req = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, json.JSONDecodeError):
                self._json(400, {"ok": False, "error": "invalid JSON"})
                return
            address = str(req.get("memberAddress", "")).strip()
            amount = str(req.get("amount", "5")).strip()
            note = str(req.get("note", "helpful answer")).strip()[:28]
            if not address:
                self._json(400, {"ok": False, "error": "memberAddress required"})
                return
            status, payload = run_stellar_cli(["create", address, amount, note])
            self._json(status, payload)
            return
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
