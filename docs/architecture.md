# Architecture

## The workflow the harness enforces

```mermaid
flowchart LR
    A[1 Target understanding] --> B[2 Vulnerability hypothesis] --> C[3 Evidence collection]
    C --> D[4 Sandbox validation] --> E[5 Expert review]
    E -->|confirmed| F[6 Patch generation] --> G[7 Repair testing]
    E -->|rejected| H[(kept in the trajectory with the reason)]
```

How it is enforced (`vulnagent/harness/harness.py`): there is no hidden state machine. Each risky tool has a precondition on recorded data:

| Tool | Allowed only when |
| --- | --- |
| `run_in_sandbox` | a hypothesis exists, evidence (code read after the hypothesis) was collected, and it is still `unverified` |
| `propose_patch` | at least one finding is `confirmed` by expert review |
| `run_tests_in_sandbox` | a patch exists |

The step's `stage` is recorded on every step, and the harness adds an `expert_review` step after each sandbox run.

## How the pieces connect

```mermaid
flowchart TB
    CLI[run.py CLI] --> LOOP[agent/loop.py]
    LOOP -->|messages, tools| ASK[models.py ask_model]
    ASK --> FAKE[fake_model.py]
    ASK --> OLL[Ollama]
    ASK --> API[OpenAI-compatible API]
    LOOP -->|tool request| HAR[harness/harness.py]
    HAR --> POL[policy.yaml]
    HAR --> PATH[paths.py]
    HAR --> APP[approvals.py: terminal / auto / recorded]
    HAR --> AUD[audit.py: logs/*.jsonl]
    HAR --> TOOLS[agent/tools.py]
    TOOLS --> SBX[sandbox/docker_runner.py]
    HAR --> TRAJ[data/: Trajectory]
    TRAJ --> EVAL[eval/: score vs GROUND_TRUTH]
```

## One run, in plain English

1. `run.py` loads settings, checks the target is under `targets/`, creates an empty trajectory and a harness.
2. The loop sends the system prompt, the goal and the tool list to `ask_model()`.
3. The model replies with a tool call (or "done"). The loop hands the call to `Harness.handle()`; it never runs a tool itself.
4. The harness checks policy → arguments → workflow order → approval, runs the tool, and appends a `Step` to the trajectory and a line to the audit log.
5. The text result goes back to the model as the next message. Refusals are written to teach: they say *what* was refused and *what to do first*.
6. When the model stops calling tools, or the step limit hits, the trajectory is saved to `data/runs/`.
7. `python -m vulnagent.eval` scores it; `--replay` re-executes the recorded tool calls.

## Design choices worth knowing

- **Reviewers are swappable.** `TerminalReviewer` (a human), `AutoReviewer` (`model_only`), `ScriptedReviewer` (tests), `RecordedReviewer` (replay).
- **Patches never touch the target.** They are applied to a temp copy, and `GROUND_TRUTH.yaml` is never copied.
- **The sandbox mounts patched code read-only.** The image holds the original code.
- **Known limit:** the sandbox entrypoint (`python app.py`) is a constant in `agent/tools.py`; making it per-target is Phase 2.
