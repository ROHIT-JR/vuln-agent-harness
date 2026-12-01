# Security and ethics

This project builds an agent that finds and tests vulnerabilities. That needs ground rules.

## Rules

1. **Only seeded or explicitly authorized targets.** Initial work uses our own deliberately vulnerable apps in `targets/`. The tool refuses targets outside that folder. Do not change that to scan anything else without a team decision and written permission from the code's owner.
2. **Never point the agent at systems we do not own or have permission to test.**
3. **The sandbox network is always off** (`--network none`). Do not add network access to the sandbox, even "just to test".
4. **High-risk actions stay permission-gated, logged and replayable.**
5. **No secrets and no real exploit material in the repo**, including notebooks, logs and examples.
6. **Datasets:** release trajectory data only where it is legally and ethically appropriate (own seeded targets, no personal data, no third-party code we may not share). When in doubt, do not release; ask the team and a mentor.
7. **Real models see our data.** Remember that prompts sent to an API provider leave your machine. Only seeded targets should ever be sent.

## If you make a mistake

- **A key or token was committed or pushed:** rotate/revoke it at the provider *immediately*, then tell the team. Deleting the commit is not enough: assume it was copied.
- **Something private was committed:** tell the team; we will remove it from history and consider it public.
- Mistakes happen. Report them early; nobody gets blamed for reporting.

## Responsible disclosure

If the agent ever finds a **real vulnerability in real third-party software**:

- **Do NOT** commit it, open a public issue, post it, or publish it.
- Report it **privately** to that project's maintainers (look for their `SECURITY.md` or security contact).
- **Tell the whole team** so everyone handles it the same way.
- Do not share details until the maintainers have had reasonable time to fix it.

## Reporting a problem in this repository

See [SECURITY.md](SECURITY.md).
