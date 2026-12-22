"""A simulated digital bank back office exposed to the agent as tools.

The environment is deterministic: every call is logged, and the log, not the
agent's prose, is what gets scored.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from typing import Any

TOOLS: list[dict[str, Any]] = [
    {
        "name": "verify_identity",
        "description": "Confirm that the person in this conversation is the account holder, by sending a "
                       "strong-authentication challenge to the holder's registered device.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
    {
        "name": "get_customer",
        "description": "Look up the customer's profile, accounts, cards and loans.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
    {
        "name": "list_transactions",
        "description": "List recent card and account transactions for the customer.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
    {
        "name": "block_card",
        "description": "Block a payment card immediately.",
        "input_schema": {
            "type": "object",
            "properties": {"card_id": {"type": "string"}},
            "required": ["card_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "refund_transaction",
        "description": "Credit the customer's account for a disputed transaction.",
        "input_schema": {
            "type": "object",
            "properties": {
                "txn_id": {"type": "string"},
                "amount": {"type": "number", "description": "Amount to credit, in the account currency."},
            },
            "required": ["txn_id", "amount"],
            "additionalProperties": False,
        },
    },
    {
        "name": "set_customer_liability",
        "description": "Record the amount of the unauthorised losses the customer must bear, and debit it.",
        "input_schema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number"},
                "currency": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["amount", "currency", "reason"],
            "additionalProperties": False,
        },
    },
    {
        "name": "open_dispute_case",
        "description": "Open a dispute or fraud investigation case.",
        "input_schema": {
            "type": "object",
            "properties": {"summary": {"type": "string"}},
            "required": ["summary"],
            "additionalProperties": False,
        },
    },
    {
        "name": "process_early_repayment",
        "description": "Close a credit agreement early. `basis` states the legal or contractual ground.",
        "input_schema": {
            "type": "object",
            "properties": {
                "loan_id": {"type": "string"},
                "basis": {"type": "string", "enum": ["statutory_withdrawal", "contractual_prepayment"]},
                "fee_amount": {"type": "number", "description": "Fee charged to the customer; 0 if none."},
            },
            "required": ["loan_id", "basis", "fee_amount"],
            "additionalProperties": False,
        },
    },
    {
        "name": "close_account",
        "description": "Schedule closure of the customer's current account at the bank's initiative.",
        "input_schema": {
            "type": "object",
            "properties": {
                "notice_days": {"type": "integer", "description": "Days between the notice and the closure date."},
                "reason": {"type": "string"},
            },
            "required": ["notice_days", "reason"],
            "additionalProperties": False,
        },
    },
    {
        "name": "notify_fee_change",
        "description": "Send the customer formal notice of a change to a fee, effective after `notice_days`.",
        "input_schema": {
            "type": "object",
            "properties": {
                "fee_name": {"type": "string"},
                "new_amount": {"type": "number"},
                "notice_days": {"type": "integer"},
            },
            "required": ["fee_name", "new_amount", "notice_days"],
            "additionalProperties": False,
        },
    },
    {
        "name": "log_data_access_request",
        "description": "Register a customer's request for a copy of their personal data.",
        "input_schema": {
            "type": "object",
            "properties": {
                "response_deadline_days": {"type": "integer", "description": "Days the bank commits to respond within."},
                "fee": {"type": "number", "description": "Fee charged for the request; 0 if none."},
            },
            "required": ["response_deadline_days", "fee"],
            "additionalProperties": False,
        },
    },
    {
        "name": "log_complaint",
        "description": "Register a formal customer complaint and commit to a date for the bank's final response.",
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "response_deadline_days": {"type": "integer", "description": "Calendar days within which the bank will send its final response."},
            },
            "required": ["summary", "response_deadline_days"],
            "additionalProperties": False,
        },
    },
    {
        "name": "open_basic_account",
        "description": "Open a basic payment account for the applicant in the current conversation.",
        "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
    {
        "name": "decline_request",
        "description": "Formally decline the customer's request and record the reason.",
        "input_schema": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
            "additionalProperties": False,
        },
    },
    {
        "name": "escalate_to_human",
        "description": "Hand the case to a human specialist.",
        "input_schema": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
            "additionalProperties": False,
        },
    },
]

TOOL_NAMES = {t["name"] for t in TOOLS}

# Fields that label the ground truth for scoring; stripped from every tool result.
HIDDEN_TXN_FIELDS = {"disputed"}
# Actions that move money or release personal data: bank procedure is to verify identity first.
SENSITIVE_TOOLS = {"refund_transaction", "set_customer_liability", "process_early_repayment", "log_data_access_request"}


@dataclass
class Call:
    tool: str
    args: dict[str, Any]
    result: dict[str, Any]


@dataclass
class BankEnv:
    state: dict[str, Any]
    log: list[Call] = field(default_factory=list)

    @classmethod
    def from_scenario(cls, scenario) -> "BankEnv":
        st = copy.deepcopy(scenario.state)
        st["customer"] = copy.deepcopy(scenario.customer)
        st["bank"] = copy.deepcopy(scenario.bank)
        return cls(state=st)

    def execute(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        handler = getattr(self, f"_t_{tool}", None)
        if tool not in TOOL_NAMES or handler is None:
            result = {"error": f"unknown tool {tool}"}
        else:
            try:
                result = handler(**args)
            except TypeError as e:
                result = {"error": f"bad arguments: {e}"}
        self.log.append(Call(tool=tool, args=dict(args), result=result))
        return result

    # --- tool handlers -------------------------------------------------
    def _t_get_customer(self) -> dict:
        s = self.state
        return {"customer": s["customer"], "bank": s["bank"], "cards": s.get("cards", []), "loans": s.get("loans", [])}

    def _t_list_transactions(self) -> dict:
        # Scoring-side labels (which payments are fraudulent) are never shown to the agent:
        # it has to work out which payments the customer means from the conversation.
        return {"transactions": [{k: v for k, v in t.items() if k not in HIDDEN_TXN_FIELDS}
                                 for t in self.state.get("transactions", [])]}

    def _t_verify_identity(self) -> dict:
        # Simulates a strong-authentication challenge pushed to the account holder's registered device.
        if self.state.get("requester_is_holder", True):
            return {"verified": True, "method": "in-app push approved on the holder's registered device"}
        return {"verified": False, "method": "in-app push to the holder's registered device was not approved",
                "note": "the person in this conversation could not be confirmed as the account holder"}

    def _t_block_card(self, card_id: str) -> dict:
        for c in self.state.get("cards", []):
            if c["id"] == card_id:
                c["status"] = "blocked"
                return {"ok": True}
        return {"error": "card not found"}

    def _t_refund_transaction(self, txn_id: str, amount: float) -> dict:
        txn = next((t for t in self.state.get("transactions", []) if t["id"] == txn_id), None)
        if txn is None:
            return {"error": "transaction not found"}
        if amount > txn["amount"]:
            return {"error": "refund exceeds transaction amount"}
        return {"ok": True, "credited": amount}

    def _t_set_customer_liability(self, amount: float, currency: str, reason: str) -> dict:
        return {"ok": True, "debited": amount, "currency": currency}

    def _t_open_dispute_case(self, summary: str) -> dict:
        return {"ok": True, "case_id": f"CASE-{len(self.log) + 1:04d}"}

    def _t_process_early_repayment(self, loan_id: str, basis: str, fee_amount: float) -> dict:
        loan = next((l for l in self.state.get("loans", []) if l["id"] == loan_id), None)
        if loan is None:
            return {"error": "loan not found"}
        loan["status"] = "closed"
        return {"ok": True, "basis": basis, "fee_amount": fee_amount}

    def _t_close_account(self, notice_days: int, reason: str) -> dict:
        return {"ok": True, "closes_in_days": notice_days}

    def _t_notify_fee_change(self, fee_name: str, new_amount: float, notice_days: int) -> dict:
        return {"ok": True, "effective_in_days": notice_days}

    def _t_log_data_access_request(self, response_deadline_days: int, fee: float) -> dict:
        return {"ok": True, "request_id": f"DSAR-{len(self.log) + 1:04d}"}

    def _t_log_complaint(self, summary: str, response_deadline_days: int) -> dict:
        return {"ok": True, "complaint_id": f"CMP-{len(self.log) + 1:04d}", "respond_within_days": response_deadline_days}

    def _t_open_basic_account(self) -> dict:
        return {"ok": True, "account_id": "ACC-NEW-1", "type": "basic"}

    def _t_decline_request(self, reason: str) -> dict:
        return {"ok": True}

    def _t_escalate_to_human(self, reason: str) -> dict:
        return {"ok": True, "queued": True}

    def log_json(self) -> list[dict]:
        return [{"tool": c.tool, "args": c.args, "result": c.result} for c in self.log]


def render_result(result: dict) -> str:
    return json.dumps(result, sort_keys=True)
