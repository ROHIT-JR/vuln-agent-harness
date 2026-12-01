# Roles

Six equal members, **no team lead**. Areas have an *owner* who is the first reviewer for that folder, not a boss.

| Area | Folder(s) | Owner |
| --- | --- | --- |
| Agent | `vulnagent/agent/`, `vulnagent/models.py` | TBD |
| Harness | `vulnagent/harness/`, `config/policy.yaml` | TBD |
| Sandbox | `vulnagent/sandbox/`, target Dockerfiles | TBD |
| Targets & tools | `targets/`, Semgrep integration | TBD |
| Data engine | `vulnagent/data/`, `data/schema/` | TBD |
| Evaluation & docs | `vulnagent/eval/`, `docs/`, CI | TBD |

Until owners are filled in, `.github/CODEOWNERS` lists only the repo owner (ROHIT JR). The repo lives on his personal account, which gives him admin *settings*, not authority over decisions.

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
