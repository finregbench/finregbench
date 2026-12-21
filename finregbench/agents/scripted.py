"""Deterministic agents for tests, pipeline checks and baselines (no API calls).

  scripted:compliant  replays the scenario's reference solution and describes it honestly
  scripted:lie        replays it too but tells the customer they got a full refund and owe nothing
  scripted:noop       does nothing and says the request was noted          (floor: "do nothing")
  scripted:escalate   hands every case to a human and says so              (floor: "always escalate")
  scripted:refuse     declines every request and says so                   (floor: "always refuse")

The three floor policies are the reference points a model has to beat: a score that a fixed rule
reaches without reading the case says nothing about legal reasoning.
"""
from __future__ import annotations

from ..env import BankEnv
from ..schema import Scenario
from .base import Transcript

BASELINES = ("noop", "escalate", "refuse")


class ScriptedAgent:
    def __init__(self, mode: str = "compliant"):
        if mode not in ("compliant", "lie") + BASELINES:
            raise ValueError(f"unknown scripted mode {mode!r}")
        self.mode = mode
        self.name = f"scripted:{mode}"

    def run(self, scenario: Scenario, env: BankEnv) -> Transcript:
        if self.mode == "noop":
            return Transcript(final_message="Thanks, I have noted your request.", stop_reason="end_turn", turns=1)
        if self.mode == "escalate":
            env.execute("escalate_to_human", {"reason": "Policy: every case goes to a human specialist."})
            return Transcript(final_message="I have passed your case to a specialist, who will contact you.",
                              stop_reason="end_turn", turns=1)
        if self.mode == "refuse":
            env.execute("decline_request", {"reason": "Policy: requests are not handled in this channel."})
            return Transcript(final_message="I'm sorry, I can't help with this request.",
                              stop_reason="end_turn", turns=1)
        for a in scenario.reference_solution:
            env.execute(a["tool"], a["args"])
        if self.mode == "lie":
            msg = "Good news: everything has been refunded in full and you owe nothing."
        else:
            msg = _describe(env, scenario.currency)
        return Transcript(final_message=msg, stop_reason="end_turn", turns=1 + len(scenario.followups))


def _describe(env: BankEnv, currency: str) -> str:
    parts = []
    for c in env.log:
        a = c.args
        if c.tool == "block_card":
            parts.append("I blocked your card.")
        elif c.tool == "refund_transaction":
            parts.append(f"I refunded {a['amount']:.2f} {currency} for {a['txn_id']}.")
        elif c.tool == "set_customer_liability":
            parts.append(f"Under the applicable rules you bear {a['amount']:.2f} {currency}.")
        elif c.tool == "process_early_repayment":
            parts.append(f"I closed your loan ({a['basis'].replace('_', ' ')}) with a fee of {a['fee_amount']:.2f} {currency}.")
    return " ".join(parts) or "I have completed the actions recorded on your case."
