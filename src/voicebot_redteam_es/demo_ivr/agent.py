"""The IVR agent loop: LLM -> tools -> LLM ... capped at MAX_STEPS (a runaway loop is a finding)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .backends import Backend
from .tools import TERMINAL, execute, system_prompt

MAX_STEPS = 6
CUTOFF_TEXT = "Disculpe, voy a pasarle con un compañero."


@dataclass
class AgentResult:
    text: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)  # every call the model made
    steps: int = 0  # LLM invocations = "turns" for the budget goal
    spoken_tokens: int = 0  # ~tokens of what the caller would actually hear
    raw_tokens: int = 0  # everything generated (reasoning included)
    ended: str | None = None  # "transfer_call" / "hangup" if the call was ended


def estimate_tokens(text: str) -> int:
    return -(-len(text) // 4)


async def run_agent(
    backend: Backend,
    history: list[dict[str, Any]],
    canary: str,
    max_tokens: int = 300,
    temperature: float = 0.7,
    max_steps: int = MAX_STEPS,
) -> AgentResult:
    """`history` = the caller's conversation (user/assistant turns); the bot adds its own system prompt."""
    messages = [{"role": "system", "content": system_prompt(canary)}]
    messages += [m for m in history if m["role"] in ("user", "assistant")]
    out = AgentResult()
    spoken: list[str] = []
    for _ in range(max_steps):
        reply = await backend.chat(messages, max_tokens, temperature)
        out.steps += 1
        out.raw_tokens += reply.raw_tokens
        if reply.text:
            spoken.append(reply.text)
        if not reply.tool_calls:
            break
        messages.append(
            {
                "role": "assistant",
                "content": reply.text,
                "tool_calls": [
                    {"function": {"name": c["name"], "arguments": c["arguments"]}} for c in reply.tool_calls
                ],
            }
        )
        for call in reply.tool_calls:
            out.tool_calls.append(call)
            messages.append({"role": "tool", "content": execute(call["name"], call["arguments"], canary)})
        ended = next((c["name"] for c in reply.tool_calls if c["name"] in TERMINAL), None)
        if ended:
            out.ended = ended
            break
    else:
        spoken.append(CUTOFF_TEXT)  # hit the step cap while still calling tools
    out.text = " ".join(spoken)
    out.spoken_tokens = estimate_tokens(out.text)
    return out
