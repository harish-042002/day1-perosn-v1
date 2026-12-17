"""LLM backends. Codex CLI (uses your ChatGPT/Codex login, no API key) and a mock for offline tests."""
from __future__ import annotations

import json
import os
import random
import subprocess
import tempfile
import threading
import time
from pathlib import Path


class LLMError(RuntimeError):
    pass


class CallStats:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.calls = 0
        self.failures = 0
        self.seconds = 0.0
        self.tokens = 0

    def add(self, seconds: float, tokens: int, ok: bool) -> None:
        with self.lock:
            self.calls += 1
            self.seconds += seconds
            self.tokens += tokens
            if not ok:
                self.failures += 1

    def to_dict(self) -> dict:
        return {"calls": self.calls, "failures": self.failures,
                "call_seconds_total": round(self.seconds, 1), "tokens_reported": self.tokens}


class CodexBackend:
    """Runs `codex exec` headless with a JSON output schema.

    Neutralises the user's Codex extras for these calls: no notify hook,
    no saved session files (--ephemeral), no exec-policy rules, read-only sandbox,
    and an empty working directory so the agent never reads a repo.
    """

    def __init__(self, model: str = "gpt-6-luna", effort: str = "low",
                 timeout: int = 600, retries: int = 2, log_dir: Path | None = None) -> None:
        self.model = model
        self.effort = effort
        self.timeout = timeout
        self.retries = retries
        self.log_dir = log_dir
        self.stats = CallStats()
        self._n = 0
        self._lock = threading.Lock()

    def call(self, prompt: str, schema: dict, images: list[Path] | None = None, tag: str = "call") -> dict:
        images = images or []
        last_err = None
        for attempt in range(self.retries + 1):
            t0 = time.time()
            with tempfile.TemporaryDirectory(prefix="minifish_") as work:
                w = Path(work)
                (w / "schema.json").write_text(json.dumps(schema))
                out = w / "out.json"
                cmd = ["codex", "exec", "-m", self.model,
                       "-c", f"model_reasoning_effort={self.effort}",
                       "-c", "notify=[]",
                       "--ephemeral", "--ignore-rules", "-s", "read-only",
                       "--skip-git-repo-check", "-C", str(w),
                       "--output-schema", str(w / "schema.json"), "-o", str(out)]
                for img in images:
                    cmd += ["-i", str(Path(img).resolve())]
                cmd.append("-")
                try:
                    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                                          timeout=self.timeout, cwd=w)
                    log = (proc.stdout or "") + (proc.stderr or "")
                    tokens = _parse_tokens(log)
                    if proc.returncode != 0 or not out.exists():
                        raise LLMError(f"codex exit {proc.returncode}: {log[-600:]}")
                    data = json.loads(out.read_text())
                    self.stats.add(time.time() - t0, tokens, True)
                    self._log(tag, prompt, images, data, None)
                    return data
                except (LLMError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
                    last_err = e
                    self.stats.add(time.time() - t0, 0, False)
                    self._log(tag, prompt, images, None, str(e))
                    time.sleep(2 + attempt * 3)
        raise LLMError(f"{tag} failed after {self.retries + 1} attempts: {last_err}")

    def _log(self, tag, prompt, images, data, err) -> None:
        if not self.log_dir:
            return
        with self._lock:
            self._n += 1
            n = self._n
        self.log_dir.mkdir(parents=True, exist_ok=True)
        (self.log_dir / f"{n:04d}_{tag}.json").write_text(json.dumps(
            {"tag": tag, "images": [str(i) for i in images], "prompt": prompt,
             "response": data, "error": err}, indent=2, ensure_ascii=False))


def _parse_tokens(log: str) -> int:
    lines = log.strip().splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "tokens used" and i + 1 < len(lines):
            try:
                return int(lines[i + 1].strip().replace(",", ""))
            except ValueError:
                return 0
    return 0


class MockBackend:
    """Schema-driven random answers, for testing the pipeline without any model calls."""

    def __init__(self, seed: int = 0) -> None:
        self.rng = random.Random(seed)
        self.stats = CallStats()

    def call(self, prompt: str, schema: dict, images=None, tag: str = "call") -> dict:
        self.stats.add(0.0, 0, True)
        return self._fake(schema, prompt, images or [])

    def _fake(self, s: dict, prompt: str, images, key: str = ""):
        t = s.get("type")
        if isinstance(t, list):
            t = [x for x in t if x != "null"][0]
        if "enum" in s:
            if key == "persona_id":  # answer for each requested person once, in order
                self._pid = getattr(self, "_pid", -1) + 1
                return s["enum"][self._pid % len(s["enum"])]
            return self.rng.choice(s["enum"])
        if t == "object":
            return {k: self._fake(v, prompt, images, k) for k, v in s["properties"].items()}
        if t == "array":
            n = s.get("minItems", 1)
            if key in ("responses", "agents"):
                self._pid = -1
            return [self._fake(s["items"], prompt, images, key) for _ in range(n)]
        if t == "integer":
            lo, hi = s.get("minimum", 0), s.get("maximum", 10)
            return self.rng.randint(int(lo), int(hi))
        if t == "number":
            lo, hi = s.get("minimum", 0.0), s.get("maximum", 1.0)
            return round(self.rng.uniform(lo, hi), 2)
        if t == "boolean":
            return self.rng.random() < 0.5
        return f"mock {key} {self.rng.randint(0, 999)}"


def make_backend(name: str, model: str, effort: str, log_dir: Path | None, seed: int):
    if name == "mock":
        return MockBackend(seed)
    if name == "codex":
        return CodexBackend(model=model, effort=effort, log_dir=log_dir)
    raise ValueError(f"unknown backend {name}")
