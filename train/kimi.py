"""Minimal Kimi (Moonshot) client over its OpenAI-compatible HTTP API. Standard library only.

Reads MOONSHOT_API_KEY and KIMI_BASE_URL from ../.env (written by set_kimi_key.sh). The key is never printed.
"""
import json
import os
import random
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFERRED = ["kimi-k2.6", "kimi-k3", "kimi-k2.7", "kimi-k2-0905-preview", "kimi-k2-turbo-preview"]


def load_env():
    env = {}
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.strip().split("=", 1)
                    env[k.strip()] = v.strip()
    return env


class Kimi:
    def __init__(self, model=None):
        env = load_env()
        self.key = env.get("MOONSHOT_API_KEY") or os.environ.get("MOONSHOT_API_KEY")
        self.base = (env.get("KIMI_BASE_URL") or os.environ.get("KIMI_BASE_URL") or "https://api.moonshot.ai/v1").rstrip("/")
        if not self.key:
            raise SystemExit("No Kimi API key found. Run ./set_kimi_key.sh first.")
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0, "calls": 0}
        self.model = model or os.environ.get("KIMI_MODEL") or self._pick_model()

    def _request(self, path, body=None, timeout=180):
        req = urllib.request.Request(
            self.base + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)

    def models(self):
        return sorted(m["id"] for m in self._request("/models").get("data", []))

    def _pick_model(self):
        ids = self.models()
        for m in PREFERRED:
            if m in ids:
                return m
        kimi = [m for m in ids if m.startswith("kimi")]
        if not kimi:
            raise SystemExit(f"No Kimi chat models on this account. Available: {ids}")
        return kimi[0]

    def chat(self, messages, json_mode=False, temperature=0.8, max_tokens=4000, retries=6):
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
        if temperature is not None:
            body["temperature"] = temperature
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        for attempt in range(retries):
            try:
                out = self._request("/chat/completions", body)
                u = out.get("usage") or {}
                self.usage["prompt_tokens"] += u.get("prompt_tokens", 0)
                self.usage["completion_tokens"] += u.get("completion_tokens", 0)
                self.usage["calls"] += 1
                return out["choices"][0]["message"].get("content") or ""
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:300]
                if e.code == 400 and "temperature" in detail and "temperature" in body:
                    body.pop("temperature")  # some Kimi models only accept their default temperature
                    continue
                if e.code == 400 and "response_format" in detail and "response_format" in body:
                    body.pop("response_format")
                    continue
                if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(min(60, 2 ** attempt + random.random() * 2))
                    continue
                raise RuntimeError(f"Kimi HTTP {e.code}: {detail}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"Kimi network error: {e}") from None
        raise RuntimeError("Kimi: out of retries")

    def chat_json(self, messages, **kw):
        text = self.chat(messages, json_mode=True, **kw)
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`").split("\n", 1)[-1]
        start, end = text.find("{"), text.rfind("}")
        return json.loads(text[start:end + 1])
