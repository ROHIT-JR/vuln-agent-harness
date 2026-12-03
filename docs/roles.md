# Roles

Six equal members, **no team lead**. Areas have an *owner* who is the first reviewer for that folder, not a boss.

| Area | Folder(s) | Owner |
| --- | --- | --- |
| Agent | `vulnagent/agent/`, `vulnagent/models.py` | unassigned |
| Harness | `vulnagent/harness/`, `config/policy.yaml` | unassigned |
| Sandbox | `vulnagent/sandbox/`, target Dockerfiles | unassigned |
| Targets & tools | `targets/`, Semgrep integration | unassigned |
| Data engine | `vulnagent/data/`, `data/schema/` | unassigned |
| Evaluation & docs | `vulnagent/eval/`, `docs/`, CI | unassigned |

Who does what is decided by the team together, not by one person. Nobody needs to be assigned yet: anyone can pick a task below, say so on the issue, and open a PR.

## What each area needs

**Agent**
- Try the `ollama` provider on the planted bug and record what goes wrong (tool-call formats, looping, ignoring refusals).
- Improve the system prompt in `agent/prompts.py` based on those runs.
- Test the `api` provider path once a provider is chosen (set a spending limit first).

**Harness**
- Review the stage preconditions in `harness/harness.py` for gaps (can the agent skip a stage another way?).
- Decide what should happen when the agent repeats a refused action many times.
- Add tests for any new rule.

**Sandbox**
- Make the sandbox entrypoint per-target (currently a constant in `agent/tools.py`).
- Check the sandbox on macOS and Windows (WSL); note any Docker differences.
- Re-review the container flags (`--network none`, read-only, limits) whenever they change.

**Targets & tools**
- Run the real Semgrep through Docker ([issue #1](https://github.com/ROHIT-JR/vuln-agent-harness/issues/1)).
- Add 5–10 more seeded bugs, with more decoys, each with `GROUND_TRUTH.yaml`, tests and a loud README.

**Data engine**
- Decide what else a trajectory should capture (timing, token counts, expert corrections) and bump `SCHEMA_VERSION` if it changes.
- Make replay also compare sandbox outputs, not only decisions and statuses.

**Evaluation & docs**
- Add a model-only vs supervised comparison table.
- Add the planned metrics (evidence completeness, reproduction success, false-positive burden).
- Read the related work (MDASH, AgentHazard, BraveGuard) and fill in the README lines.
- Keep README and `docs/` in step with the code.

While areas are unassigned, `.github/CODEOWNERS` lists only the repo owner (ROHIT JR) as a placeholder. The repo lives on his personal account, which gives him admin *settings*, not authority over decisions.

## Weekly integration: a rotating duty, not a person

Each week a different member:

1. runs the full demo end to end (fake model, and Ollama once it works),
2. merges that week's reviewed pull requests,
3. writes a short note in `docs/weekly/` (what merged, what broke, what is next).

| Week | Member |
| --- | --- |
| 1 | TBD |
| 2 | TBD |
| 3 | TBD |
| 4 | TBD |
| 5 | TBD |
| 6 | TBD |
