## What changed
<!-- One or two sentences. Link the issue/task. -->

## How it was tested
- [ ] `ruff check .` passes
- [ ] `pytest` passes
- [ ] I ran the demo: `python -m vulnagent.run --target targets/cmd_injection_app --provider fake --mode model_only`

## Docs
- [ ] This PR changes behaviour, and I **updated the README** where it describes that behaviour (or nothing in the README is affected)
- [ ] Docs / roadmap updated if needed

## Safety checklist
- [ ] No secrets (keys, tokens, passwords) anywhere in the diff
- [ ] No real targets or real-world exploit material
- [ ] Sandbox / harness untouched, **or** a teammate reviewed those changes carefully
- [ ] No `data/runs/` or `logs/` files committed
