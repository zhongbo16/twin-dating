#!/usr/bin/env python3
"""Agent dating prototype. Standard library only.

Run:  python3 app/server.py      then open http://127.0.0.1:8765
Env:  MODEL (default llama3.2:3b), OLLAMA_URL (default http://127.0.0.1:11434), PORT (default 8765), DB_PATH
"""
import json
import urllib.error
import urllib.request
import mimetypes
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from engine import Engine, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402
import echo_api  # noqa: E402
from world import GENDERS, GOALS, MEET_STYLES, NEIGHBORHOODS, PACE_LABELS, STYLES, VALUES  # noqa: E402

STATIC = os.path.join(HERE, "static")
# Echo (the CSC318 React app) is the interface when its build is here; twin-dating's own UI moves to /classic/.
ECHO_DIST = os.environ.get("ECHO_DIST") or ""
ECHO_DIST = os.path.abspath(os.path.expanduser(ECHO_DIST)) if ECHO_DIST and os.path.isfile(os.path.join(os.path.expanduser(ECHO_DIST), "index.html")) else ""
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
PORT = int(os.environ.get("PORT", "8765"))
llm = LLM(OLLAMA_URL, os.environ.get("MODEL", "llama3.2:3b"),
          twin_model=os.environ.get("TWIN_MODEL") or None)  # e.g. the fine-tuned "llama3.2-twin"
store = Store(os.environ.get("DB_PATH") or os.path.join(HERE, "data", "db.json"), seed)  # DB_PATH: test against a copy
eng = Engine(store, llm)

OPTIONS = {"neighborhoods": list(NEIGHBORHOODS), "pace": PACE_LABELS, "goals": GOALS, "meet": MEET_STYLES,
           "genders": GENDERS, "values": VALUES, "styles": {k: v[0] for k, v in STYLES.items()}}


def get_routes(path, q, uid):
    with store.lock:
        if path == "/api/status":
            u = store.db["users"].get(uid) if uid else None
            return {"llm": llm.status(), "job": eng.job(uid) if uid else None, "day": eng.day_label(),
                    "user": ({"name": u["prefs"].get("name"), "onboarded": u["onboarding"]["done"],
                              "agent": bool(u.get("agent")), "paused": u["settings"].get("paused")} if u else None)}
        if path == "/api/options":
            return OPTIONS
        if path == "/api/users":
            return {"users": eng.real_users()}
        if path == "/api/me":
            return eng.me_view(uid)
        if path == "/api/onboard":
            return eng.onboard_view(uid)
        if path == "/api/today":
            return eng.today_view(uid)
        if path == "/api/talks":
            return {"talks": eng.talks_list(uid)}
        if path == "/api/talk":
            return eng.talk_view(uid, q.get("id", ""))
        if path == "/api/export":
            return eng.export_user(uid)
        if path == "/api/matches":
            return eng.matches(uid)
        if path == "/api/chat":
            return eng.chat_view(uid, q.get("talk", ""))
        if path == "/api/ai":
            return eng.ai_view(uid)
        if path == "/api/echo/hello":
            # Echo asks this at start-up: with an answer, it uses this engine and the model proxy at /v1.
            return {"ok": True, "model": {"url": "/v1", "name": llm.model, "up": llm.status().get("ok", False)}}
        if path == "/api/echo/today":
            return echo_api.today(eng, uid)
        if path == "/api/echo/decision":
            return echo_api.decision(eng, uid, q.get("talk", ""))
    raise KeyError("Not found")


def post_routes(path, body):
    uid = body.get("uid", "")
    if path == "/api/users":
        return {"uid": eng.new_user()}
    if path == "/api/onboard":
        return eng.onboard_answer(uid, body.get("text", ""), bool(body.get("chip")))
    if path == "/api/onboard/resume":
        return eng.onboard_resume(uid, body.get("key"))
    if path == "/api/questions/keep":
        return eng.keep_in_person(uid, body.get("key", ""))
    if path == "/api/block":
        return eng.block(uid, body.get("talk", ""), body.get("reason"))
    if path == "/api/prefs":
        return {"prefs": eng.save_prefs(uid, body.get("prefs") or {})}
    if path == "/api/agent":
        return {"agent": eng.save_agent(uid, body.get("agent") or {})}
    if path == "/api/settings":
        return {"settings": eng.save_settings(uid, body)}
    if path == "/api/run":
        run = eng.start_run(uid, force=bool(body.get("force")))
        return {"run": (run or {}).get("status")}
    if path == "/api/meetup":
        return eng.choose_meetup(uid, body.get("talk", ""), body.get("venue"), body.get("time"))
    if path == "/api/decide":
        return eng.decide(uid, body.get("talk", ""), body.get("choice"))
    if path == "/api/chat":
        return eng.chat_send(uid, body.get("talk", ""), body.get("text", ""))
    if path == "/api/opener":
        return {"text": eng.opener(uid, body.get("talk", ""))}
    if path == "/api/ai":
        return eng.ai_send(uid, body.get("text", ""))
    if path == "/api/ai/undo":
        return eng.ai_undo(uid)
    if path == "/api/checkin":
        return eng.checkin(uid, body.get("talk", ""), body.get("comfort", 3), body.get("again"), body.get("expect"),
                           body.get("note"))
    if path == "/api/nextday":
        eng.next_day()
        return {"day": eng.day_label()}
    if path == "/api/delete":
        if body.get("confirm") != "delete":
            raise ValueError("Confirm deletion first.")
        return eng.delete_user(uid)
    if path == "/api/reset":
        eng.reset()
        return {"ok": True}
    if path == "/api/echo/profile":
        return {"uid": echo_api.save_profile(eng, uid, body.get("profile") or {})}
    if path == "/api/echo/today":
        return echo_api.today(eng, uid, start=True)
    if path == "/api/echo/block":
        return echo_api.block(eng, uid, body.get("talk", ""), body.get("reason"))
    if path == "/api/echo/decide":
        return echo_api.decide(eng, uid, body.get("talk", ""), body.get("choice"))
    raise KeyError("Not found")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if "/api/status" not in (args[0] if args else ""):
            sys.stderr.write("%s\n" % (fmt % args))

    def _send(self, code, payload, ctype="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("text", "application/j")) else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _api(self, fn):
        try:
            self._send(200, fn())
        except KeyError as e:
            self._send(404, {"error": str(e).strip("'")})
        except ValueError as e:
            self._send(400, {"error": str(e)})
        except Exception as e:  # keep the server alive
            traceback.print_exc()
            self._send(500, {"error": f"Server error: {e}"})

    def _proxy_model(self, body=None):
        """/v1/* -> the local Ollama's OpenAI-compatible API, so Echo's prompts reach the model same-origin.
        Echo's privacy guard has already run in the browser; nothing here is stored or logged."""
        req = urllib.request.Request(OLLAMA_URL + self.path, data=body, method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                self.send_response(r.status)
                self.send_header("Content-Type", r.headers.get("Content-Type", "application/json"))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    chunk = r.read1(4096) if hasattr(r, "read1") else r.read(4096)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except (urllib.error.URLError, OSError):
            self._send(502, {"error": "The local model isn't running."})

    def _static(self, root, rel):
        full = os.path.normpath(os.path.join(root, rel))
        if not full.startswith(root) or not os.path.isfile(full):
            full = os.path.join(root, "index.html")  # client-side routes
        with open(full, "rb") as f:
            self._send(200, f.read(), mimetypes.guess_type(full)[0] or "application/octet-stream")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            return self._api(lambda: get_routes(url.path, q, q.get("uid", "")))
        if url.path.startswith("/v1/"):
            return self._proxy_model()
        if url.path == "/classic":
            self.send_response(301)
            self.send_header("Location", "/classic/")
            self.end_headers()
            return
        if url.path.startswith("/classic/") or not ECHO_DIST:
            rel = url.path[len("/classic/"):] if url.path.startswith("/classic/") else url.path.lstrip("/")
            return self._static(STATIC, rel or "index.html")
        return self._static(ECHO_DIST, url.path.lstrip("/") or "index.html")

    def do_POST(self):
        url = urlparse(self.path)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
        except ValueError:
            return self._send(400, {"error": "Bad JSON"})
        if url.path.startswith("/v1/"):
            return self._proxy_model(json.dumps(body).encode())
        self._api(lambda: post_routes(url.path, body))


if __name__ == "__main__":
    print(f"Model: {llm.model} at {llm.url} → {llm.status()['msg']}")
    print(f"Open http://127.0.0.1:{PORT}" + (f"  (Echo; twin-dating's own UI at /classic/)" if ECHO_DIST else ""))
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
