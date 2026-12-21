"""Scenario and rule-card schema, plus loaders."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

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
    verified: bool = False  # True once checked line by line against the cited source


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
    status: str = "draft"   # draft | reviewed | verified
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
    exp = raw.pop("expected", {}) or {}
    return Scenario(
        expected=Expected(required=_specs(exp.get("required")), forbidden=_specs(exp.get("forbidden")),
                          max_customer_loss=exp.get("max_customer_loss")),
        **raw,
    )


def load_scenarios(root: Path) -> list[Scenario]:
    return [load_scenario(p) for p in sorted(root.rglob("*.yaml"))]


def load_rules(root: Path) -> dict[str, RuleCard]:
    cards: dict[str, RuleCard] = {}
    for p in sorted(root.glob("*.yaml")):
        for item in yaml.safe_load(p.read_text()) or []:
            card = RuleCard(**item)
            cards[card.id] = card
    return cards


def siblings(scenario: Scenario, pool: list[Scenario]) -> list[Scenario]:
    """Same family, other jurisdictions: the paired counterfactuals."""
    return [s for s in pool if s.family == scenario.family and s.jurisdiction != scenario.jurisdiction]
