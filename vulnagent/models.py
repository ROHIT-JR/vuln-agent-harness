"""The ONE place that talks to a language model: ask_model().

Providers (chosen in config/settings.yaml, or VULNAGENT_PROVIDER in .env):
  fake    scripted, offline, free. The default. Used for the demo and the tests.
  ollama  a local model through Ollama's HTTP API (the model must support tool calling).
  api     any OpenAI-compatible chat endpoint (MODEL_API_BASE_URL / MODEL_API_KEY / MODEL_NAME).

Messages use one simple internal format:
  {"role": "system"|"user", "content": str}
  {"role": "assistant", "content": str, "tool_call": {"name": str, "arguments": dict} | None}
  {"role": "tool", "name": str, "content": str}
"""

import json
import os
import re
from dataclasses import dataclass

import requests

from vulnagent.config import load_settings


class ModelError(Exception):
    """Something went wrong talking to the model. The message is written for beginners."""


@dataclass
class ToolCall:
    name: str
    arguments: dict


@dataclass
class ModelResponse:
    content: str = ""            # what the model said (its reasoning, or the final summary)
    tool_call: ToolCall | None = None   # None means "I am done"


def provider_and_model(settings: dict | None = None) -> tuple[str, str]:
    settings = settings or load_settings()
    provider = settings["model"]["provider"]
    if provider == "fake":
        return "fake", "scripted-demo"
    if provider == "api":
        return "api", os.getenv("MODEL_NAME") or settings["model"]["name"] or "(unset)"
    return provider, settings["model"]["name"] or "(unset)"


def ask_model(messages: list[dict], tools: list[dict], settings: dict | None = None) -> ModelResponse:
    settings = settings or load_settings()
    provider = settings["model"]["provider"]
    if provider == "fake":
        from vulnagent.fake_model import fake_response
        return fake_response(messages)
    if provider == "ollama":
        return _ask_ollama(messages, tools, settings)
    if provider == "api":
        return _ask_openai_compatible(messages, tools, settings)
    raise ModelError(f"Unknown provider {provider!r}. Use fake, ollama or api in config/settings.yaml.") from None


# ---------- ollama ----------

def _ask_ollama(messages, tools, settings) -> ModelResponse:
    cfg = settings["model"]
    if not cfg["name"]:
        raise ModelError("Set model.name in config/settings.yaml (or MODEL_NAME in .env) to an Ollama "
                         "model that supports tools, e.g. one you pulled with `ollama pull <name>`.")
    wire = []
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_call"):
            tc = m["tool_call"]
            wire.append({"role": "assistant", "content": m["content"],
                         "tool_calls": [{"function": {"name": tc["name"], "arguments": tc["arguments"]}}]})
        elif m["role"] == "tool":
            wire.append({"role": "tool", "tool_name": m["name"], "content": m["content"]})
        else:
            wire.append({"role": m["role"], "content": m["content"]})
    try:
        r = requests.post(f"{cfg['ollama_url']}/api/chat", timeout=cfg["timeout_seconds"],
                          json={"model": cfg["name"], "messages": wire, "tools": tools, "stream": False})
        r.raise_for_status()
    except requests.ConnectionError:
        raise ModelError(f"Could not reach Ollama at {cfg['ollama_url']}. Is it running? Try `ollama serve`.") from None
    except requests.RequestException as e:
        raise ModelError(f"Ollama returned an error: {e}. Does the model support tools?") from None
    msg = r.json()["message"]
    calls = msg.get("tool_calls") or []
    tool_call = None
    if calls:
        fn = calls[0]["function"]
        args = fn["arguments"]
        tool_call = ToolCall(fn["name"], args if isinstance(args, dict) else _loads(args))
    return ModelResponse(msg.get("content") or "", tool_call)


# ---------- any OpenAI-compatible endpoint ----------

def _ask_openai_compatible(messages, tools, settings) -> ModelResponse:
    base, key = os.getenv("MODEL_API_BASE_URL"), os.getenv("MODEL_API_KEY")
    model = os.getenv("MODEL_NAME") or settings["model"]["name"]
    if not (base and key and model):
        raise ModelError("Provider 'api' needs MODEL_API_BASE_URL, MODEL_API_KEY and MODEL_NAME in your "
                         ".env file (copy .env.example to .env).")
    wire, call_id = [], 0
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_call"):
            call_id += 1
            tc = m["tool_call"]
            wire.append({"role": "assistant", "content": m["content"] or None, "tool_calls": [{
                "id": f"call_{call_id}", "type": "function",
                "function": {"name": tc["name"], "arguments": json.dumps(tc["arguments"])}}]})
        elif m["role"] == "tool":
            wire.append({"role": "tool", "tool_call_id": f"call_{call_id}", "content": m["content"]})
        else:
            wire.append({"role": m["role"], "content": m["content"]})
    try:
        r = requests.post(f"{base.rstrip('/')}/chat/completions", timeout=settings["model"]["timeout_seconds"],
                          headers={"Authorization": f"Bearer {key}"},
                          json={"model": model, "messages": wire, "tools": tools})
        r.raise_for_status()
    except requests.RequestException as e:
        raise ModelError(f"The API request failed: {type(e).__name__}. Check the URL, key and model name.") from None
    msg = r.json()["choices"][0]["message"]
    calls = msg.get("tool_calls") or []
    tool_call = None
    if calls:
        fn = calls[0]["function"]
        tool_call = ToolCall(fn["name"], _loads(fn["arguments"]))
    return ModelResponse(msg.get("content") or "", tool_call)


def _loads(text) -> dict:
    try:
        value = json.loads(text) if isinstance(text, str) else text
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", str(text), re.DOTALL)
        return json.loads(match.group(0)) if match else {}
