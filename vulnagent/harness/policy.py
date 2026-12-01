"""Look up what the harness should do with a tool, from config/policy.yaml."""

from dataclasses import dataclass

ACTIONS = {"allow", "allow_in_sandbox", "require_approval", "deny"}


@dataclass
class Rule:
    risk: str
    action: str


class Policy:
    def __init__(self, tools: dict):
        self.rules = {name: Rule(**cfg) for name, cfg in tools.items()}
        for name, rule in self.rules.items():
            if rule.action not in ACTIONS:
                raise ValueError(f"policy for {name}: unknown action {rule.action!r}")

    def rule_for(self, tool: str) -> Rule:
        # Anything not listed is denied.
        return self.rules.get(tool, Rule(risk="unknown", action="deny"))
