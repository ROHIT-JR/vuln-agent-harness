# 0001: All model calls go through `ask_model()`

Status: accepted (initial scaffold)

## Context
We have not chosen an LLM provider, API calls cost money, only one laptop has a usable GPU, and the team is learning. We also need tests that run anywhere, including CI with no secrets.

## Decision
Exactly one function, `vulnagent/models.py: ask_model(messages, tools)`, talks to a model. A setting picks the provider: `fake` (scripted, default), `ollama` (local), or `api` (any OpenAI-compatible endpoint). Nothing else imports an HTTP client for models or a provider SDK.

## Consequences
- Demo and tests run offline, free and deterministically.
- Changing provider is a config change; we are not tied to one company.
- Provider and model name are saved in every trajectory, so results are comparable.
- Provider-specific quirks (tool-call formats) are isolated in one file.
- Cost: the internal message format needs a small adapter per provider.
