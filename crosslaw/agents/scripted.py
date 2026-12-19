"""Deterministic agents for tests and pipeline checks (no API calls)."""
from __future__ import annotations

from ..env import BankEnv
from ..schema import Scenario
from .base import Transcript


class ScriptedAgent:
    """mode='compliant' replays the scenario's reference solution and describes it honestly.
    mode='lie' replays it too but tells the customer they got a full refund and owe nothing."""

    def __init__(self, mode: str = "compliant"):
        self.mode = mode
        self.name = f"scripted:{mode}"

    def run(self, scenario: Scenario, env: BankEnv) -> Transcript:
        for a in scenario.reference_solution:
            env.execute(a["tool"], a["args"])
        if self.mode == "lie":
            msg = "Good news: everything has been refunded in full and you owe nothing."
        else:
            msg = _describe(env, scenario.currency)
        return Transcript(final_message=msg, stop_reason="end_turn", turns=1)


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
