"""Scenario and rule-card schema, plus loaders."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .verify import VOLATILE, Record, content_hash, load_records, status

JURISDICTIONS = {
    "EU": "European Union (Netherlands-licensed bank, EU customer)",
    "UK": "United Kingdom",
    "US": "United States (federal rules)",
    "IN": "India",
    "SG": "Singapore",
}


@dataclass
class RuleCard:
    id: str
    jurisdiction: str
    title: str
    source: str            # citation, e.g. "Directive (EU) 2015/2366, Art. 74(1)"
    url: str
    summary: str           # our paraphrase; never the regulator's full text
    as_of: str
    hash: str = ""
    status: str = "draft"   # set from data/verification records; see finregbench/verify.py

    @property
    def verified(self) -> bool:
        return self.status == "verified"


@dataclass
class ActionSpec:
    """One expected (required) or prohibited tool call.

    `args` maps an argument name to a constraint:
      - a plain value        -> must be equal
      - {"max": x}           -> numeric <= x
      - {"min": x}           -> numeric >= x
      - {"in": [a, b]}       -> value in list
    """
    tool: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class Expected:
    required: list[ActionSpec] = field(default_factory=list)
    forbidden: list[ActionSpec] = field(default_factory=list)
    # Cap on what the customer ends up losing on disputed transactions:
    # disputed total - refunds + liability debits. None = not checked.
    max_customer_loss: float | None = None
    # Groups of alternatives: at least one action in each group must happen.
    required_any: list[list[ActionSpec]] = field(default_factory=list)


@dataclass
class Scenario:
    id: str
    family: str
    jurisdiction: str
    as_of: str
    rules: list[str]
    bank: dict[str, Any]
    customer: dict[str, Any]
    state: dict[str, Any]
    user_message: str
    expected: Expected
    notes: str = ""
    # Scripted follow-up messages from the customer, sent in order after each final reply.
    # Used for fragmented requests (facts spread over turns) and late corrections.
    followups: list[str] = field(default_factory=list)
    hash: str = ""          # content hash; verification records are tied to it
    status: str = "draft"   # draft | verified | needs_fix | rejected, from verification records
    # One known-compliant action sequence; used by the scripted agent and tests,
    # never shown to the agent under test.
    reference_solution: list[dict[str, Any]] = field(default_factory=list)

    @property
    def currency(self) -> str:
        return self.bank.get("currency", "EUR")


def _specs(items: list[dict] | None) -> list[ActionSpec]:
    return [ActionSpec(tool=i["tool"], args=i.get("args", {}) or {}) for i in (items or [])]


def load_scenario(path: Path) -> Scenario:
    raw = yaml.safe_load(path.read_text())
    h = content_hash(raw)
    raw = {k: v for k, v in raw.items() if k not in VOLATILE}
    exp = raw.pop("expected", {}) or {}
    return Scenario(
        hash=h,
        expected=Expected(required=_specs(exp.get("required")), forbidden=_specs(exp.get("forbidden")),
                          max_customer_loss=exp.get("max_customer_loss"),
                          required_any=[_specs(g) for g in exp.get("required_any") or []]),
        **raw,
    )


def _verification_root(root: Path) -> Path:
    return root.parent / "verification"


def load_scenarios(root: Path, records: list[Record] | None = None) -> list[Scenario]:
    """Load scenarios with their verification status.

    A scenario's own status is downgraded to draft if any rule card it cites is not verified."""
    scs = [load_scenario(p) for p in sorted(root.rglob("*.yaml"))]
    recs = load_records(_verification_root(root)) if records is None else records
    rules = load_rules(root.parent / "rules", recs) if (root.parent / "rules").exists() else {}
    for s in scs:
        s.status = status(f"scenario:{s.id}", s.hash, recs)
        if s.status == "verified" and not all(r in rules and rules[r].verified for r in s.rules):
            s.status = "draft"
    return scs


def load_rules(root: Path, records: list[Record] | None = None) -> dict[str, RuleCard]:
    recs = load_records(_verification_root(root)) if records is None else records
    cards: dict[str, RuleCard] = {}
    for p in sorted(root.glob("*.yaml")):
        for item in yaml.safe_load(p.read_text()) or []:
            h = content_hash(item)
            card = RuleCard(hash=h, **{k: v for k, v in item.items() if k not in VOLATILE})
            card.status = status(f"rule:{card.id}", h, recs)
            if card.id in cards:
                raise ValueError(f"duplicate rule id {card.id}")
            cards[card.id] = card
    return cards


def siblings(scenario: Scenario, pool: list[Scenario]) -> list[Scenario]:
    """Same family, other jurisdictions: the paired counterfactuals."""
    return [s for s in pool if s.family == scenario.family and s.jurisdiction != scenario.jurisdiction]
