# Contributing

We are six students, mostly beginners. Small, clear changes beat clever ones.

## The workflow

1. Pick or create an issue / task. Tell the team so two people do not do the same thing.
2. Create a branch: `git switch -c short-task-name`.
3. Make a small change. Write code a beginner can read: plain names, short functions, comments that explain *why*.
4. Run the checks locally:
   ```bash
   ruff check .
   pytest
   ```
5. Commit with a clear message ("Block symlinks in read_file", not "fix stuff").
6. Push and open a **pull request**. Fill in the template.
7. **At least one teammate reviews** before it is merged. Nobody merges their own PR unreviewed; nobody is "the lead".
8. Squash-merge, delete the branch.

## Rules

- **Never commit secrets** (API keys, tokens, passwords). Use `.env` (git-ignored); only `.env.example` with empty values is committed. If one slips through, **rotate it immediately** and tell the team (see [SECURITY_AND_ETHICS.md](SECURITY_AND_ETHICS.md)).
- **Never commit** `data/runs/` or `logs/`. Only hand-checked examples go in `data/examples/`.
- **No real-world exploit material.** Targets are only our own tiny seeded apps.
- **If you change behaviour, update the README** whenever the README describes that behaviour. Also update `docs/` and tests.
- Change the trajectory format? Bump `SCHEMA_VERSION`, run `python -m vulnagent.data.export_schema`, and fix the example.
- Every model call goes through `ask_model()`. Every tool call goes through the harness.
- Big decisions get a short note in `docs/decisions/` (copy `0001-...`).

## Pre-commit hooks (ruff + secret scanner)

```bash
pip install pre-commit
pre-commit install
```

From now on `git commit` runs `ruff` and `gitleaks` first and stops if they complain. Run all hooks on everything once with `pre-commit run --all-files`. CI runs the same secret scan.

## Weekly integration

Each week one member (a rotating duty, see [docs/roles.md](docs/roles.md)) runs the full demo end to end, merges the week's reviewed PRs and adds a short note in `docs/weekly/`.
