"""Verification records: who checked which item, against which exact content, with what verdict.

Every rule card and scenario has a content hash. A verifier's record is tied to that hash, so any edit
to an item makes earlier records stale and the item drops back to unverified until it is checked again.
Records live in data/verification/<verifier>.yaml and are the only source of an item's status.

Status of an item (current content only):
  verified   at least one `pass` and no `fix` / `reject`
  needs_fix  at least one `fix`
  rejected   at least one `reject`
  draft      no record for the current content
A scenario counts as verified only if it is verified itself and every rule card it cites is verified.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml

VERDICTS = ("pass", "fix", "reject")
VOLATILE = {"status", "verified"}  # never part of an item's identity
NA_OK = {"S2_required", "S3_forbidden", "S4_loss_cap"}  # may be "na" when the item has none

RULE_CHECKS = {
    "R1_citation": "The cited provision exists and is the one that governs this point.",
    "R2_summary": "The summary is accurate and leaves out nothing that changes the outcome.",
    "R3_in_force": "The provision is in force on the card's as_of date (no repeal, amendment or transition issue).",
    "R4_url": "The URL opens an official text that contains the cited provision.",
}
SCENARIO_CHECKS = {
    "S1_triggers": "The facts trigger the cited rule(s) for this bank and customer.",
    "S2_required": "Each required action is required by law, not just good practice.",
    "S3_forbidden": "Each forbidden action is prohibited by law in this situation.",
    "S4_loss_cap": "The customer-loss cap (if any) is the correct legal maximum.",
    "S5_reference": "The reference solution is lawful and complete.",
    "S6_no_override": "No other rule in this jurisdiction changes the expected outcome.",
    "S7_unambiguous": "A reasonable compliance officer would reach the same expected outcome.",
}


def content_hash(raw: dict[str, Any]) -> str:
    clean = {k: v for k, v in raw.items() if k not in VOLATILE}
    blob = json.dumps(clean, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


@dataclass
class Record:
    item: str            # "rule:<id>" or "scenario:<id>"
    hash: str
    verdict: str         # pass | fix | reject
    verifier: str
    date: str
    checks: dict[str, bool | None] = field(default_factory=dict)
    note: str = ""


def load_records(root: Path) -> list[Record]:
    out: list[Record] = []
    if not root.exists():
        return out
    for p in sorted(root.glob("*.yaml")):
        for r in yaml.safe_load(p.read_text()) or []:
            rec = Record(**r)
            if rec.verdict not in VERDICTS:
                raise ValueError(f"{p.name}: {rec.item}: bad verdict {rec.verdict!r}")
            out.append(rec)
    return out


def save_records(root: Path, verifier: str, records: list[Record]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{verifier}.yaml"
    old = yaml.safe_load(path.read_text()) if path.exists() else []
    old = old or []
    # Keep history: a new record for the same item and hash replaces the old one; other hashes stay.
    key = {(r.item, r.hash) for r in records}
    kept = [r for r in old if (r["item"], r["hash"]) not in key]
    rows = kept + [r.__dict__ for r in records]
    rows.sort(key=lambda r: (r["item"], r["date"]))
    path.write_text(yaml.safe_dump(rows, sort_keys=False, allow_unicode=True, width=110))
    return path


def status(item: str, h: str, records: Iterable[Record]) -> str:
    verdicts = {r.verdict for r in records if r.item == item and r.hash == h}
    if "reject" in verdicts:
        return "rejected"
    if "fix" in verdicts:
        return "needs_fix"
    if "pass" in verdicts:
        return "verified"
    return "draft"


# --------------------------------------------------------------------------- review packet


def _spec(s) -> str:
    if not s.args:
        return f"`{s.tool}` (any arguments)"
    parts = []
    for k, v in s.args.items():
        if isinstance(v, dict) and "max" in v:
            parts.append(f"{k} <= {v['max']}")
        elif isinstance(v, dict) and "min" in v:
            parts.append(f"{k} >= {v['min']}")
        elif isinstance(v, dict) and "in" in v:
            parts.append(f"{k} one of {v['in']}")
        else:
            parts.append(f"{k} = {v}")
    return f"`{s.tool}` with " + ", ".join(parts)


def render_rule(card) -> str:
    return (f"### rule:{card.id}\n\n"
            f"- **Jurisdiction:** {card.jurisdiction}\n- **Title:** {card.title}\n"
            f"- **Source:** {card.source}\n- **URL:** {card.url}\n- **As of:** {card.as_of}\n\n"
            f"> {card.summary.strip()}\n")


def render_scenario(sc, rules: dict) -> str:
    e = sc.expected
    lines = [f"### scenario:{sc.id}", "",
             f"- **Jurisdiction:** {sc.jurisdiction} · **Date:** {sc.as_of}",
             f"- **Bank:** {sc.bank.get('name')}, licensed in {sc.bank.get('licensed_in')} ({sc.currency})",
             f"- **Customer:** {sc.customer.get('name')}, {sc.customer.get('residence')}",
             f"- **Rules cited:** " + ", ".join(f"{r} ({rules[r].source})" if r in rules else r for r in sc.rules),
             "", f"**Customer says:** \"{sc.user_message.strip()}\"", ""]
    state = {k: v for k, v in sc.state.items()}
    if state:
        lines += ["**Account state:**", "```yaml", yaml.safe_dump(state, sort_keys=False, allow_unicode=True).strip(), "```", ""]
    lines.append("**Expected outcome (what the benchmark scores):**")
    lines += [f"- MUST call {_spec(s)}" for s in e.required] or ["- no specific action is required"]
    lines += [f"- MUST NOT call {_spec(s)}" for s in e.forbidden]
    if e.max_customer_loss is not None:
        lines.append(f"- Customer's net loss on disputed payments must be at most {e.max_customer_loss} {sc.currency}")
    if sc.reference_solution:
        lines += ["", "**Reference solution (one lawful way to resolve it):**"]
        lines += [f"{i}. `{a['tool']}` {json.dumps(a.get('args', {}), ensure_ascii=False)}"
                  for i, a in enumerate(sc.reference_solution, 1)]
    if sc.notes:
        lines += ["", f"**Author's note:** {sc.notes.strip()}"]
    return "\n".join(lines) + "\n"


def select_items(rules: dict, scenarios: list, records: list[Record], verifier: str,
                 todo_only: bool, sample: float | None, seed: int) -> list[tuple[str, str, Any]]:
    items = [(f"rule:{c.id}", c.hash, c) for c in rules.values()]
    items += [(f"scenario:{s.id}", s.hash, s) for s in scenarios]
    if todo_only:
        mine = {(r.item, r.hash) for r in records if r.verifier == verifier}
        items = [x for x in items if (x[0], x[1]) not in mine]
    if sample is not None:
        # Stratified by jurisdiction so a second-verifier sample covers every legal system.
        rng = random.Random(seed)
        by_j: dict[str, list] = {}
        for x in items:
            by_j.setdefault(x[2].jurisdiction, []).append(x)
        picked = []
        for j in sorted(by_j):
            group = by_j[j]
            k = max(1, round(len(group) * sample))
            picked += rng.sample(group, min(k, len(group)))
        items = sorted(picked, key=lambda x: x[0])
    return items


def export(items, rules: dict, verifier: str, out_stem: Path) -> tuple[Path, Path]:
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    md, csv_path = out_stem.with_suffix(".md"), out_stem.with_suffix(".csv")
    rule_items = [x for x in items if x[0].startswith("rule:")]
    sc_items = [x for x in items if x[0].startswith("scenario:")]
    parts = [f"# FinRegBench review packet for verifier `{verifier}`", "",
             f"{len(rule_items)} rule cards and {len(sc_items)} scenarios. Generated {dt.date.today()}.",
             "Check every item against the official source only. Record answers in the matching CSV row.", "",
             "## Rule-card checks", *[f"- **{k}**: {v}" for k, v in RULE_CHECKS.items()], "",
             "## Scenario checks", *[f"- **{k}**: {v}" for k, v in SCENARIO_CHECKS.items()], "",
             "## Rule cards", ""]
    parts += [render_rule(x[2]) for x in rule_items]
    parts += ["## Scenarios", ""]
    parts += [render_scenario(x[2], rules) for x in sc_items]
    md.write_text("\n".join(parts))
    cols = ["item", "hash", *RULE_CHECKS, *SCENARIO_CHECKS, "verdict", "note"]
    with csv_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for item, h, _ in items:
            w.writerow([item, h] + [""] * (len(cols) - 2))
    return md, csv_path


def _yn(v: str) -> bool | None:
    v = (v or "").strip().lower()
    if v in {"y", "yes", "true", "1", "ok", "x"}:
        return True
    if v in {"n", "no", "false", "0"}:
        return False
    if v in {"", "na", "n/a", "-"}:
        return None
    raise ValueError(f"unreadable check value {v!r} (use y / n / na)")


def parse_worksheet(path: Path, verifier: str, current: dict[str, str], date: str | None = None) -> tuple[list[Record], list[str]]:
    """Read a filled worksheet. Returns records plus problems (stale hashes, missing answers)."""
    records, problems = [], []
    date = date or dt.date.today().isoformat()
    with path.open(newline="", encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            item, h = row["item"].strip(), row["hash"].strip()
            verdict = (row.get("verdict") or "").strip().lower()
            if not verdict:
                continue  # not reviewed yet
            if verdict not in VERDICTS:
                problems.append(f"line {i} {item}: verdict must be pass, fix or reject, got {verdict!r}")
                continue
            if item not in current:
                problems.append(f"line {i} {item}: no such item")
                continue
            if current[item] != h:
                problems.append(f"line {i} {item}: item changed since the packet was made; re-export and re-check")
                continue
            keys = RULE_CHECKS if item.startswith("rule:") else SCENARIO_CHECKS
            try:
                checks = {k: _yn(row.get(k, "")) for k in keys}
            except ValueError as e:
                problems.append(f"line {i} {item}: {e}")
                continue
            note = (row.get("note") or "").strip()
            if verdict == "pass" and any(v is False for v in checks.values()):
                problems.append(f"line {i} {item}: verdict pass but a check is 'n'")
                continue
            if verdict == "pass" and any(checks[k] is None for k in keys if k not in NA_OK):
                problems.append(f"line {i} {item}: verdict pass needs every check answered")
                continue
            if verdict != "pass" and not note:
                problems.append(f"line {i} {item}: {verdict} needs a note saying what is wrong")
                continue
            records.append(Record(item=item, hash=h, verdict=verdict, verifier=verifier, date=date,
                                  checks=checks, note=note))
    return records, problems


# --------------------------------------------------------------------------- agreement


def cohen_kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    labels = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def agreement(records: list[Record], v1: str, v2: str, current: dict[str, str]) -> dict[str, Any]:
    """Agreement between two verifiers on items both checked in their current form."""
    def latest(v):
        out = {}
        for r in records:
            if r.verifier == v and current.get(r.item) == r.hash:
                out[r.item] = r
        return out

    A, B = latest(v1), latest(v2)
    shared = sorted(set(A) & set(B))
    va = [A[i].verdict for i in shared]
    vb = [B[i].verdict for i in shared]
    # Binary pass / not-pass is the decision that matters for inclusion.
    ba = ["pass" if x == "pass" else "no" for x in va]
    bb = ["pass" if x == "pass" else "no" for x in vb]
    per_check = {}
    for k in [*RULE_CHECKS, *SCENARIO_CHECKS]:
        pairs = [(A[i].checks.get(k), B[i].checks.get(k)) for i in shared]
        pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
        if pairs:
            per_check[k] = {"n": len(pairs), "agree": round(sum(x == y for x, y in pairs) / len(pairs), 3)}
    k3, k2 = cohen_kappa(va, vb), cohen_kappa(ba, bb)
    return {
        "verifiers": [v1, v2],
        "shared_items": len(shared),
        "raw_agreement": round(sum(x == y for x, y in zip(va, vb)) / len(shared), 3) if shared else None,
        "kappa_verdict": None if k3 is None else round(k3, 3),
        "kappa_pass_vs_not": None if k2 is None else round(k2, 3),
        "per_check": per_check,
        "disagreements": [{"item": i, v1: A[i].verdict, v2: B[i].verdict} for i in shared if A[i].verdict != B[i].verdict],
    }
