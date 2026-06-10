from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class LLMResult:
    backend: str
    model: str
    text: str


def _post_json(url: str, payload: dict, *, timeout_s: int) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        return json.loads(body)


def run_llm(
    prompt: str,
    *,
    backend: str | None = None,
    model: str | None = None,
    timeout_s: int = 180,
) -> LLMResult:
    backend = (backend or os.getenv("REPOLYZE_LLM_BACKEND") or "ollama").lower()

    if backend == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        model = model or os.getenv("OLLAMA_MODEL", "llama3.2:1b")

        payload = {"model": model, "prompt": prompt, "stream": False}
        try:
            data = _post_json(f"{base_url}/api/generate", payload, timeout_s=timeout_s)
        except Exception as e:
            raise LLMError(
                "Ollama request failed. Ensure Ollama is running. "
                f"base_url={base_url}. Error: {e}"
            ) from e

        text = (data.get("response") or "").strip()
        return LLMResult(backend="ollama", model=model, text=text)

    raise LLMError(f"Unknown backend: {backend}")