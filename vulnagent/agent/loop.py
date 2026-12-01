"""The agent loop: think -> act -> observe -> repeat.

The loop never runs a tool itself. It hands every tool request to the harness.
"""

from collections.abc import Callable

from vulnagent.agent.prompts import SYSTEM_PROMPT
from vulnagent.agent.tools import tool_schemas
from vulnagent.models import ModelResponse, ask_model


def run_agent(harness, goal: str, max_steps: int, settings: dict,
              ask: Callable[..., ModelResponse] = ask_model) -> tuple[str, str]:
    """Returns (final_summary, end_reason)."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": goal}]
    tools = tool_schemas()
    for _ in range(max_steps):
        response = ask(messages, tools, settings)
        if response.tool_call is None:
            return response.content, "model_finished"
        call = response.tool_call
        result = harness.handle(call.name, call.arguments, reasoning=response.content)
        messages.append({"role": "assistant", "content": response.content,
                         "tool_call": {"name": call.name, "arguments": call.arguments}})
        messages.append({"role": "tool", "name": call.name, "content": result})
    return "Stopped: step limit reached.", "step_limit"
