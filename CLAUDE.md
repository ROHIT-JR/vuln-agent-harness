# CLAUDE.md

Context for AI coding sessions in this repo.

## What this is
`vuln-agent-harness`: a **student learning project** (six equal members, no lead) inspired by the problem statement "Towards Automated Vulnerability Discovery and Repair with Safety-Governed AI Agents". Not affiliated with its authors, Microsoft, or the related papers (MDASH, AgentHazard arXiv 2604.02947, BraveGuard arXiv 2606.01166). The repo is **public**.

Three components: (1) a vulnerability-research agent, (2) an expert-in-the-loop safety harness, (3) a security data engine that saves full trajectories. Current phase: a "walking skeleton" on one planted bug (`targets/cmd_injection_app`, CWE-78, plus a decoy).

## Workflow the harness enforces
target understanding → vulnerability hypothesis → evidence collection → sandbox validation → expert review → patch generation → repair testing. A model's first answer is never a finding. High-risk actions are permission-gated, logged and replayable. Failed and rejected attempts are kept with the reason.

## Hard rules
- **Public repo: no secrets, ever.** Only `.env.example` with empty values. Never commit `data/runs/` or `logs/`.
- No real-world exploit material; targets are only our own seeded apps under `targets/`.
- Sandbox network is always off. Never edit a target in place. Never read or expose `GROUND_TRUTH.yaml` to the agent.
- Everything runs with `--provider fake` and no GPU. Sandbox steps need Docker and must fail with a friendly message without it.
- Ask before: creating the GitHub repo, pushing, installing large software.
- Any behaviour change must update the README if it describes that behaviour.

## Code style (beginners will read this)
Small files, plain names, short functions, comments that explain *why*. No agent frameworks (no LangChain etc.). Small libraries only (pydantic, pyyaml, requests, python-dotenv, pytest, ruff). Only `ask_model()` talks to a model; only `Harness.handle()` runs tools.

## Layout
`vulnagent/` (models.py, fake_model.py, agent/, harness/, sandbox/, data/, eval/), `config/` (settings.yaml, policy.yaml), `targets/`, `data/` (schema, examples), `tests/`, `docs/`.

## Commands
```
pip install -r requirements-dev.txt
ruff check . && pytest
python -m vulnagent.run --target targets/cmd_injection_app --provider fake --mode model_only
python -m vulnagent.eval data/runs/
python -m vulnagent.data.export_schema   # after changing data/models.py
```
