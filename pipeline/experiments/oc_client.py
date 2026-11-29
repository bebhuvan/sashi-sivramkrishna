"""Minimal client for a local `opencode serve` instance.

OpenCode's free Zen models (opencode/*-free) refuse direct HTTP calls
("FreeTierError: can only be used from within OpenCode"), so we drive them
through opencode's own headless server, which is the supported route.

Gotcha (verified 2026-10-20): the free-tier gate also rejects requests that use
a custom agent whose system prompt replaces OpenCode's (403 FreeTierError). So use a
built-in agent; "plan" is read-only (no edit/bash), and the image is inline, so the
model has no reason to call tools.

    opencode serve --pure --port 4096      # from any scratch directory

Then: OC = OpenCodeClient(); OC.ask("opencode/mimo-v2.6-flash-free", prompt, image_path)
"""

from __future__ import annotations

import base64
import mimetypes
import time
from pathlib import Path

import httpx


class OpenCodeClient:
    def __init__(self, base: str = "http://127.0.0.1:4096", agent: str = "plan", timeout: float = 600):
        self.base = base.rstrip("/")
        self.agent = agent
        self.http = httpx.Client(timeout=timeout)

    def ask(self, model: str, prompt: str, image: str | Path | None = None) -> dict:
        provider, model_id = model.split("/", 1)
        sid = self.http.post(f"{self.base}/session", json={"title": f"exp {model_id}"}).json()["id"]
        parts: list[dict] = [{"type": "text", "text": prompt}]
        if image is not None:
            p = Path(image)
            mime = mimetypes.guess_type(p.name)[0] or "image/png"
            b64 = base64.b64encode(p.read_bytes()).decode()
            parts.append({"type": "file", "mime": mime, "filename": p.name, "url": f"data:{mime};base64,{b64}"})
        body = {
            "agent": self.agent,
            "model": {"providerID": provider, "modelID": model_id},
            "parts": parts,
        }
        t0 = time.time()
        r = self.http.post(f"{self.base}/session/{sid}/message", json=body)
        dt = time.time() - t0
        r.raise_for_status()
        data = r.json()
        info = data.get("info", {})
        text = "".join(pt.get("text", "") for pt in data.get("parts", []) if pt.get("type") == "text")
        err = info.get("error")
        try:
            self.http.delete(f"{self.base}/session/{sid}")
        except Exception:
            pass
        return {
            "text": text,
            "seconds": round(dt, 1),
            "tokens": info.get("tokens"),
            "error": err,
            "finish": info.get("finish"),
            "part_types": [pt.get("type") for pt in data.get("parts", [])],
        }
