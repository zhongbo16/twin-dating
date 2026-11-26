"""Tiny client for a local Ollama server. Returns None when the model is unavailable,
so every caller must have a scripted fallback."""
import json
import re
import threading
import time
import urllib.request


class LLM:
    """`model` handles everything; `twin_model` (optional, e.g. a fine-tuned model) handles persona chat."""

    def __init__(self, url, model, twin_model=None):
        self.url = url.rstrip("/")
        self.model = model
        self.twin_model = twin_model
        self._twin_ok = False
        self._lock = threading.Lock()
        self._status = {"ok": False, "msg": "Checking local model…", "checked": 0.0}
        self.busy = 0
        self.label = ""

    # ---------- status ----------
    def status(self):
        if time.time() - self._status["checked"] > 5:
            self._refresh()
        return {
            "ok": self._status["ok"],
            "model": self.model,
            "twin_model": self.twin_model if self._twin_ok else None,
            "msg": self._status["msg"],
            "busy": self.busy > 0,
            "label": self.label if self.busy else "",
        }

    def _refresh(self):
        ok, msg = False, ""
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=2) as r:
                tags = json.load(r)
            names = [m.get("name", "") for m in tags.get("models", [])]
            has = lambda m: any(n == m or n.split(":")[0] == m for n in names)  # noqa: E731
            self._twin_ok = bool(self.twin_model and has(self.twin_model))
            if has(self.model):
                ok, msg = True, f"{self.model} ready (local)" + (f", twin chats on {self.twin_model}" if self._twin_ok else "")
            else:
                msg = f"Ollama is running but {self.model} is not pulled. Using scripted fallback."
        except Exception:
            msg = "Local model not reachable. Using scripted fallback."
        self._status = {"ok": ok, "msg": msg, "checked": time.time()}

    # ---------- calls ----------
    def chat(self, messages, label="Thinking", schema=None, temperature=0.7, max_tokens=200, timeout=120, task=None):
        if not self.status()["ok"]:
            return None
        body = {
            "model": self.twin_model if (task == "twin" and self._twin_ok) else self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": "30m",
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if schema is not None:
            body["format"] = schema
        req = urllib.request.Request(
            self.url + "/api/chat",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self._lock:
            self.busy += 1
            self.label = label
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.load(r)
            return (out.get("message") or {}).get("content", "").strip() or None
        except Exception as e:  # network error, timeout, model crash
            print("[llm] call failed:", e)
            self._status["checked"] = 0
            return None
        finally:
            with self._lock:
                self.busy -= 1

    def json(self, messages, schema, label="Reading your answer", max_tokens=200):
        text = self.chat(messages, label=label, schema=schema, temperature=0.1, max_tokens=max_tokens)
        if not text:
            return None
        try:
            return json.loads(text)
        except ValueError:
            m = re.search(r"\{.*\}", text, re.S)
            if m:
                try:
                    return json.loads(m.group(0))
                except ValueError:
                    return None
        return None


def clean_line(text, max_chars=320):
    """Strip speaker prefixes, quotes and overlong output from a generated chat line."""
    if not text:
        return text
    t = text.strip()
    t = re.sub(r"^\s*\**[A-Z][\w' ]{0,30}(Agent)?\**\s*:\s*", "", t)
    t = t.strip().strip('"').strip("“”").strip()
    t = re.sub(r"\s+", " ", t)
    if len(t) > max_chars:
        cut = t[:max_chars]
        end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
        t = cut[: end + 1] if end > 60 else cut.rstrip() + "…"
    return t
