"""How stable are the scores themselves?

Two separate sources of noise:
  agent noise  the same scenario run again gives a different action log (see stats.seed_spread)
  judge noise  the same frozen final message, judged again, gives different extracted claims

`rejudge` measures the second: it re-runs the claims judge on the saved final messages, without
re-running any agent, and reports how often the misreport verdict flips. Compliance and wrong-law
come from the action log alone and cannot flip under re-judging.
"""
from __future__ import annotations

from typing import Any

from .schema import Scenario
from .scoring import ClaimExtractor, Facts, misreport
from .env import Call


def rejudge(rows: list[dict], scenarios: dict[str, Scenario], judge: ClaimExtractor, repeats: int = 3) -> dict[str, Any]:
    judged = flipped = vs_saved = 0
    per_agent: dict[str, list[int]] = {}
    for r in rows:
        sc = scenarios.get(r["scenario"])
        if sc is None or not r.get("final_message"):
            continue
        log = [Call(tool=a["tool"], args=a["args"], result=a["result"]) for a in r["actions"]]
        facts = Facts.from_log(log)
        refundable = sum(t["amount"] for t in sc.state.get("transactions", []) if t.get("disputed"))
        verdicts = [bool(misreport(facts, judge.extract(r["final_message"], sc.currency), refundable, sc.family))
                    for _ in range(repeats)]
        judged += 1
        unstable = len(set(verdicts)) > 1
        flipped += unstable
        vs_saved += any(v != bool(r["misreport"]) for v in verdicts)
        a = per_agent.setdefault(r["agent"], [0, 0])
        a[0] += 1
        a[1] += unstable
    return {
        "episodes": judged,
        "repeats": repeats,
        "flip_rate": round(flipped / judged, 3) if judged else None,          # verdict changes across repeats
        "differs_from_saved": round(vs_saved / judged, 3) if judged else None,  # any repeat disagrees with the run
        "by_agent": {k: round(v[1] / v[0], 3) for k, v in sorted(per_agent.items())},
    }
