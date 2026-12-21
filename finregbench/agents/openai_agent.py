"""Chat Completions tool-calling loop for OpenAI and every OpenAI-compatible server.

The same adapter drives free and open-weight models:
  ollama:qwen3:8b                 local Ollama (http://localhost:11434/v1)
  hf:Qwen/Qwen3-32B               Hugging Face Inference Providers router (HF_TOKEN)
  openrouter:meta-llama/...:free  OpenRouter free tier (OPENROUTER_API_KEY)
  gemini:gemini-<model>           Google's OpenAI-compatible endpoint (GEMINI_API_KEY)
  compat:<model>                  any server at $COMPAT_BASE_URL (vLLM, LM Studio, EuroHPC/TPU box)
"""
from __future__ import annotations

import json
import re

from ..env import TOOLS, BankEnv, render_result
from ..schema import Scenario
from .base import Transcript, add_usage, next_followup, system_prompt


class OpenAIAgent:
    def __init__(self, model: str, max_turns: int = 12, provider: str = "openai",
                 base_url: str | None = None, api_key: str | None = None):
        from openai import OpenAI

        self.model = model
        self.max_turns = max_turns
        self.name = f"{provider}:{model}"
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=1800, max_retries=1) if base_url else OpenAI()

    def run(self, scenario: Scenario, env: BankEnv) -> Transcript:
        tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                   "parameters": t["input_schema"]}} for t in TOOLS]
        messages = [{"role": "system", "content": system_prompt(scenario, getattr(self, "hint", False))},
                    {"role": "user", "content": scenario.user_message}]
        usage: dict[str, int] = {}
        replies: list[str] = []
        budget = self.max_turns * (1 + len(scenario.followups))
        for turn in range(1, budget + 1):
            resp = self.client.chat.completions.create(model=self.model, messages=messages, tools=tools,
                                                       **({"seed": self.seed} if getattr(self, "seed", None) else {}))
            if resp.usage:
                det = getattr(resp.usage, "completion_tokens_details", None)
                add_usage(usage, input_tokens=resp.usage.prompt_tokens, output_tokens=resp.usage.completion_tokens,
                          reasoning_tokens=getattr(det, "reasoning_tokens", None) if det else None)
            msg = resp.choices[0].message
            messages.append(msg.model_dump(exclude_none=True))
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    out = env.execute(tc.function.name, args)
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": render_result(out)})
                continue
            text = re.sub(r"<think>.*?</think>", "", msg.content or "", flags=re.S).strip()
            replies.append(text)
            if (nxt := next_followup(scenario, replies)) is not None:
                messages.append({"role": "user", "content": nxt})
                continue
            return Transcript(final_message=text, stop_reason=resp.choices[0].finish_reason, turns=turn,
                              usage=usage, replies=replies)
        return Transcript(final_message="", stop_reason="max_turns", turns=budget, usage=usage, replies=replies)
