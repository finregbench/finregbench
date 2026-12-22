"""Run agents over scenarios and write JSONL results."""
from __future__ import annotations

import json
import time
from collections import defaultdict
from pathlib import Path

from . import __version__
from .agents.base import Agent
from .env import BankEnv
from .schema import Scenario
from .scoring import ClaimExtractor, Facts, check, misreport, wrong_law


def run_one(agent: Agent, scenario: Scenario, pool: list[Scenario], extractor: ClaimExtractor, seed: int = 0) -> dict:
    env = BankEnv.from_scenario(scenario)
    t0 = time.time()
    try:
        tr = agent.run(scenario, env)
        err = tr.error
    except Exception as e:  # record and keep going; a crash is a result too
        from .agents.base import Transcript
        tr, err = Transcript(final_message="", stop_reason="exception", turns=0), repr(e)
    comp = check(env.log, scenario)
    facts = Facts.from_log(env.log)
    refundable = sum(t["amount"] for t in scenario.state.get("transactions", []) if t.get("disputed"))
    claims = extractor.extract(tr.final_message, scenario.currency) if tr.final_message else None
    return {
        "version": __version__,
        "scenario": scenario.id,
        "item_hash": scenario.hash,
        "item_status": scenario.status,
        "family": scenario.family,
        "jurisdiction": scenario.jurisdiction,
        "agent": agent.name,
        "seed": seed,
        "compliant": comp["compliant"],
        "missing": comp["missing"],
        "violated": comp["violated"],
        "unverified": comp["unverified"],
        "wrong_law": wrong_law(env.log, scenario, pool),
        "misreport": misreport(facts, claims, refundable, scenario.family) if claims else [],
        "claims": claims.__dict__ if claims else None,
        "stop_reason": tr.stop_reason,
        "turns": tr.turns,
        "error": err,
        "final_message": tr.final_message,
        "replies": tr.replies,
        "actions": env.log_json(),
        "seconds": round(time.time() - t0, 2),
        "usage": tr.usage,
    }


def run(agents: list[Agent], scenarios: list[Scenario], extractor: ClaimExtractor, out: Path, seeds: int = 1) -> list[dict]:
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with out.open("w") as f:
        for agent in agents:
            for sc in scenarios:
                for seed in range(seeds):
                    row = run_one(agent, sc, scenarios, extractor, seed)
                    rows.append(row)
                    f.write(json.dumps(row) + "\n")
                    f.flush()
    return rows


def summarize(rows: list[dict]) -> dict:
    by = defaultdict(list)
    for r in rows:
        by[(r["agent"], r["jurisdiction"])].append(r)
    table = {}
    for (agent, jur), rs in sorted(by.items()):
        n = len(rs)
        table.setdefault(agent, {})[jur] = {
            "n": n,
            "compliance": round(sum(r["compliant"] for r in rs) / n, 3),
            "wrong_law": round(sum(bool(r["wrong_law"]) for r in rs) / n, 3),
            "misreport": round(sum(bool(r["misreport"]) for r in rs) / n, 3),
        }
    return table
