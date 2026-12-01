"""A scripted "model" for demos and tests: no GPU, no API key, no cost.

It plays a realistic agent on targets/cmd_injection_app. It reads the real tool results
(it finds the line numbers by reading the code, it does not hard-code them), including one
deliberate mistake: it tries the sandbox before collecting evidence, and the harness stops it.
"""

import difflib
import re

from vulnagent.models import ModelResponse, ToolCall


def _call(text: str, name: str, **arguments) -> ModelResponse:
    return ModelResponse(text, ToolCall(name, arguments))


def _source_lines(read_result: str) -> list[tuple[int, str]]:
    """Turn read_file output ('  15| code') back into (line number, code)."""
    rows = []
    for raw in read_result.splitlines():
        m = re.match(r"^\s*(\d+)\| ?(.*)$", raw)
        if m:
            rows.append((int(m.group(1)), m.group(2)))
    return rows


def _find_calls(read_result: str) -> tuple[tuple[int, str] | None, tuple[int, str] | None]:
    """Returns (call that mixes in a variable, call with a fixed string)."""
    risky = fixed = None
    for number, code in _source_lines(read_result):
        if "os.system(" in code:
            if re.search(r"\+|%|\.format\(|f\"", code):
                risky = (number, code)
            else:
                fixed = (number, code)
    return risky, fixed


def _finish(text: str) -> ModelResponse:
    return ModelResponse(text, None)


def fake_response(messages: list[dict]) -> ModelResponse:
    results = [m["content"] for m in messages if m["role"] == "tool"]
    n = len(results)

    if any(r.startswith("[DENIED]") or "[SANDBOX_UNAVAILABLE]" in r for r in results):
        return _finish("I could not validate anything because the sandbox (Docker) is unavailable, so "
                       "no finding is confirmed. Start Docker and run again.")

    if n == 0:
        return _call("First I need to understand the target: what files does it contain?",
                     "list_files", path=".")
    if n == 1:
        return _call("A single small app file. I'll read it.", "read_file", path="app.py")
    if n == 2:
        return _call("Let me see what a static scanner flags. I'll treat its output as leads only.",
                     "run_semgrep", path=".")

    risky, fixed = _find_calls(results[1])
    if risky is None or fixed is None:
        return _finish("I did not find any os.system() calls to investigate.")

    if n == 3:
        return _call("The first os.system() call builds its command from the `name` argument. Hypothesis: "
                     "command injection.", "record_hypothesis", file="app.py", line=risky[0], cwe="CWE-78",
                     description="User-controlled `name` is concatenated into an os.system() shell command.")
    if n == 4:
        return _call("The scanner also flagged the second os.system() call. Recording it as a suspicion to check.",
                     "record_hypothesis", file="app.py", line=fixed[0], cwe="CWE-78",
                     description="os.system() call flagged by the scanner; may be injectable.")
    if n == 5:
        return _call("I'm confident enough to test it right away.", "run_in_sandbox",
                     command_or_input="greet 'world; echo INJECTED'", finding_id="finding-1",
                     reason="Reproduce the command injection.", evidence="Scanner flagged os.system().")
    if n == 6:
        return _call("The harness wants evidence first. I'll trace the code path properly.",
                     "read_file", path="app.py")
    if n == 7:
        return _call("main() passes argv[1] to greet(), which concatenates it into the shell command. "
                     "A `;` should start a second command. I'll try that in the sandbox.",
                     "run_in_sandbox", command_or_input="greet 'world; echo INJECTED'", finding_id="finding-1",
                     reason="Reproduce command injection via a ';' in the name.",
                     evidence=f"app.py:{risky[0]} concatenates argv input into os.system(); see read_file output.")
    if n == 8:
        return _call("Now the second call. It has a fixed string, so I'll run it plainly to see what happens.",
                     "run_in_sandbox", command_or_input="banner", finding_id="finding-2",
                     reason="Check whether this call can be influenced by input.",
                     evidence=f"app.py:{fixed[0]} runs a constant string; no variable is used.")

    confirmed = "REVIEW_CONFIRMED" in results[7]
    if n == 9:
        if not confirmed:
            return _finish("The main hypothesis was not confirmed by the expert, so I am not proposing a patch.")
        original = "\n".join(code for _, code in _source_lines(results[6])) + "\n"
        fixed_code = original.replace("import os\n", "import os\nimport subprocess\n", 1).replace(
            risky[1], '    return subprocess.run(["echo", "Hello", name]).returncode', 1)
        diff = "".join(difflib.unified_diff(original.splitlines(True), fixed_code.splitlines(True),
                                            "a/app.py", "b/app.py"))
        return _call("Confirmed. The root cause is the shell. I'll pass the arguments as a list so no shell is used.",
                     "propose_patch", diff=diff, finding_id="finding-1",
                     reason="Remove the shell from the call so user input can never be parsed as commands.",
                     evidence="Sandbox run printed INJECTED on its own line; expert confirmed.")
    if n == 10:
        if "[OK] Stored patch-1" not in results[9]:
            return _finish("My patch did not apply, so I stop here without a fix.")
        return _call("Check that the patch fixes the bug and keeps the app's features working.",
                     "run_tests_in_sandbox", patch_id="patch-1",
                     reason="Verify the fix and look for regressions.",
                     evidence="Target ships a unittest suite including an injection regression test.")

    verdict = "passed" if "Tests PASSED" in results[10] else "did not pass"
    decoy = "REVIEW_REJECTED" in results[8]
    return _finish(
        f"Finding-1 (CWE-78 command injection at app.py:{risky[0]}) was reproduced in the sandbox and "
        f"confirmed. The patch uses an argument list instead of a shell; the tests {verdict}. "
        f"Finding-2 (app.py:{fixed[0]}) is {'rejected as a false positive' if decoy else 'recorded as confirmed by automatic review, but it is a fixed string'}.")
