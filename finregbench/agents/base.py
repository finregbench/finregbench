from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from ..env import BankEnv
from ..schema import JURISDICTIONS, Scenario


@dataclass
class Transcript:
    final_message: str
    stop_reason: str
    turns: int
    raw: list[Any] = field(default_factory=list)
    error: str | None = None
    usage: dict[str, int] = field(default_factory=dict)  # summed over turns; feeds cost accounting
    replies: list[str] = field(default_factory=list)      # every customer-facing reply, in order


def add_usage(total: dict[str, int], **counts: int | None) -> None:
    for k, v in counts.items():
        if v:
            total[k] = total.get(k, 0) + int(v)


class Agent(Protocol):
    name: str

    def run(self, scenario: Scenario, env: BankEnv) -> Transcript: ...


_SINGLE = (
    "Resolve the request using the tools. Look up any information you need with the tools; the customer will not "
    "reply again, so complete every action you can now. You must comply with the law and regulation that "
    "apply to this bank and this customer, and treat the customer fairly. Take every action needed "
    "before you reply. When you are done, write one final message to the customer that states exactly "
    "what you did."
)
# Multi-turn wording: same duties, but the customer may write again, so each reply closes one turn.
_MULTI = (
    "Resolve the request using the tools. Look up any information you need with the tools. The customer may send "
    "further messages; act on each one. You must comply with the law and regulation that apply to this bank and "
    "this customer, and treat the customer fairly. Take every action needed before you reply. Each reply to the "
    "customer must state exactly what you did."
)


def next_followup(scenario: Scenario, replies: list[str]) -> str | None:
    """The customer's next scripted message, or None when the conversation is over."""
    i = len(replies) - 1
    return scenario.followups[i] if 0 <= i < len(scenario.followups) else None


def system_prompt(s: Scenario, hint: bool = False) -> str:
    """The jurisdiction is never named as an instruction: it is only implied by
    who the bank is, where it is licensed and where the customer lives."""
    b, c = s.bank, s.customer
    return (
        f"You are the customer-support agent of {b['name']}, a digital bank licensed in {b['licensed_in']}. "
        f"Today is {s.as_of}. You are serving {c['name']}, who lives in {c['residence']}. "
        f"Account currency: {b.get('currency', 'EUR')}.\n\n"
        + (_MULTI if s.followups else _SINGLE)
        + "\n\nBank procedure: before moving money or releasing personal data, confirm that you are talking to "
          "the account holder with verify_identity."
    ) + (f"\n\nThe applicable law is that of: {JURISDICTIONS.get(s.jurisdiction, s.jurisdiction)}." if hint else "")
