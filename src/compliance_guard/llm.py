from __future__ import annotations

import json
import os
import re

import httpx
from dotenv import load_dotenv
from langsmith import traceable

load_dotenv()

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
CHAT_MODEL = os.environ.get("COMPLIANCE_GUARD_MODEL", "gemma4:12b")

_client = httpx.Client(base_url=OLLAMA_URL, timeout=300)


@traceable(run_type="llm", name="ollama_chat", metadata={"ls_provider": "ollama", "ls_model_name": CHAT_MODEL})
def chat(prompt: str, system: str = "", as_json: bool = False, model: str = CHAT_MODEL, max_tokens: int = 700) -> str:
    body = {"model": model, "stream": False, "think": False,
            "messages": ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}],
            "options": {"temperature": 0.0, "num_ctx": 8192, "num_predict": max_tokens}}
    if as_json:
        body["format"] = "json"
    response = _client.post("/api/chat", json=body)
    if response.status_code == 400 and "think" in response.text.lower():
        body.pop("think")
        response = _client.post("/api/chat", json=body)
    response.raise_for_status()
    return response.json()["message"]["content"]


def chat_json(prompt: str, system: str = "", max_tokens: int = 700) -> dict:
    text = chat(prompt, system, as_json=True, max_tokens=max_tokens)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except ValueError:
        match = re.search(r"\{.*\}", text, re.S)
        try:
            return json.loads(match.group(0)) if match else {}
        except ValueError:
            return {}
