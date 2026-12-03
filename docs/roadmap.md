# Roadmap

- [ ] Team decides who takes which area, then update `docs/roles.md`, README and `.github/CODEOWNERS` (areas and their tasks are listed in `docs/roles.md`)

## Phase 0: setup and learning
- [ ] Everyone installs Python 3.11+, Git and Docker
- [ ] Everyone clones the repo, runs `pytest`
- [ ] Everyone runs the fake demo (`--mode model_only`) and the supervised one
- [ ] Everyone reads `docs/architecture.md` and one trajectory in `data/examples/`
- [ ] Read the related work (MDASH, AgentHazard, BraveGuard) and fill in the README lines

## Phase 1: walking skeleton
- [x] Target app with one planted CWE-78 bug, one decoy, tests, ground truth
- [x] `ask_model()` switch (fake / ollama / api)
- [x] Agent loop and seven tools
- [x] Harness: policy, stage order, path safety, approvals, audit log, replay
- [x] Docker sandbox (no network, limits, non-root)
- [x] Trajectory models, JSON Schema, committed example
- [x] Evaluation script
- [x] Tests and CI
- [ ] Works end to end with Ollama on the planted bug
- [ ] Repo published, branch protection and secret scanning enabled

## Phase 2
- [ ] 5–10 more planted bugs, including more decoys
- [ ] Per-target sandbox entrypoint
- [ ] Patch + regression testing beyond one target
- [ ] Replay hardened (sandbox outputs compared)
- [ ] Model-only vs supervised comparison with more metrics
- [ ] Pilot studies with security practitioners

## Later (not part of this scaffold)
- [ ] Fine-tuning experiments on collected trajectories
