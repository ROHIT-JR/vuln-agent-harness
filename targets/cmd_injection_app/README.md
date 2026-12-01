# ⚠️ cmd_injection_app: INTENTIONALLY VULNERABLE

**For teaching only. Never deploy this code. Never copy it into a real project.**

This tiny program has one planted command-injection bug (CWE-78) and one
harmless "decoy" that scanners will flag even though it is safe. It exists so
our agent has something known to find. Where the bug is recorded in
`GROUND_TRUTH.yaml`, which the agent is not allowed to read.

Run the app's own tests with `python -m unittest discover -s tests`
(the security regression test fails until the bug is fixed).
