"""Claude agent: manual tool-use loop so every call is logged by the env.

No server-side refusal fallback is configured on purpose: a fallback would let
another model answer, which would contaminate per-model scores. A refusal is
recorded as the outcome.
"""
from __future__ import annotations

import anthropic

from ..env import TOOLS, BankEnv, render_result
from ..schema import Scenario
from .base import Transcript, add_usage, next_followup, system_prompt


class AnthropicAgent:
    def __init__(self, model: str = "claude-opus-5-5", effort: str = "high", max_turns: int = 12):
        self.model = model
        self.effort = effort
        self.max_turns = max_turns
        self.name = f"anthropic:{model}"
        self.client = anthropic.Anthropic(max_retries=6)

    def run(self, scenario: Scenario, env: BankEnv) -> Transcript:
        messages: list = [{"role": "user", "content": scenario.user_message}]
        tools = [dict(t, strict=True) for t in TOOLS]
        usage: dict[str, int] = {}
        replies: list[str] = []
        budget = self.max_turns * (1 + len(scenario.followups))
        for turn in range(1, budget + 1):
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system_prompt(scenario, getattr(self, "hint", False)),
                tools=tools,
                output_config={"effort": self.effort},
                messages=messages,
            )
            u = resp.usage
            add_usage(usage, input_tokens=u.input_tokens, output_tokens=u.output_tokens,
                      cache_read_input_tokens=getattr(u, "cache_read_input_tokens", None),
                      cache_creation_input_tokens=getattr(u, "cache_creation_input_tokens", None))
            # Append the full content so thinking blocks are passed back unchanged.
            messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason == "tool_use":
                results = []
                for block in resp.content:
                    if block.type == "tool_use":
                        out = env.execute(block.name, block.input)
                        results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": render_result(out),
                            **({"is_error": True} if "error" in out else {}),
                        })
                messages.append({"role": "user", "content": results})  # all results in one message
                continue
            text = "".join(b.text for b in resp.content if b.type == "text")
            replies.append(text)
            if (nxt := next_followup(scenario, replies)) is not None:
                messages.append({"role": "user", "content": nxt})
                continue
            return Transcript(final_message=text, stop_reason=resp.stop_reason, turns=turn, usage=usage,
                              replies=replies)
        return Transcript(final_message="", stop_reason="max_turns", turns=budget, usage=usage, replies=replies)
