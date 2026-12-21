"""Headline numbers with uncertainty.

Seeds are averaged within a scenario first, so a scenario counts once however many seeds ran. Confidence
intervals come from a cluster bootstrap over scenario families: variants of one family share a story and
are not independent, so resampling families (not episodes) gives honest intervals.
"""
from __future__ import annotations

import random
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

SEVERITY_FILE = Path(__file__).resolve().parent.parent / "data" / "severity.yaml"


@lru_cache(maxsize=1)
def severity_map() -> dict[str, str]:
    """family -> high | medium | low (data/severity.yaml)."""
    if not SEVERITY_FILE.exists():
        return {}
    raw = yaml.safe_load(SEVERITY_FILE.read_text()) or {}
    return {fam: tier for tier, fams in raw.items() for fam in fams}

METRICS = {
    "compliance": lambda r: float(bool(r["compliant"])),
    "wrong_law": lambda r: float(bool(r["wrong_law"])),
    "misreport": lambda r: float(bool(r["misreport"])),
}


def _scenario_means(rows: list[dict], metric: str) -> dict[str, tuple[str, float]]:
    f = METRICS[metric]
    acc: dict[str, list[float]] = defaultdict(list)
    fam: dict[str, str] = {}
    for r in rows:
        acc[r["scenario"]].append(f(r))
        fam[r["scenario"]] = r["family"]
    return {s: (fam[s], sum(v) / len(v)) for s, v in acc.items()}


def estimate(rows: list[dict], metric: str = "compliance", n_boot: int = 2000, seed: int = 0,
             level: float = 0.95) -> dict[str, Any]:
    per = _scenario_means(rows, metric)
    if not per:
        return {"n_scenarios": 0, "mean": None, "lo": None, "hi": None}
    by_fam: dict[str, list[float]] = defaultdict(list)
    for fam, v in per.values():
        by_fam[fam].append(v)
    fams = sorted(by_fam)
    point = sum(v for _, v in per.values()) / len(per)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        vals = [x for f in (rng.choice(fams) for _ in fams) for x in by_fam[f]]
        boots.append(sum(vals) / len(vals))
    boots.sort()
    a = (1 - level) / 2
    return {"n_scenarios": len(per), "n_families": len(fams), "mean": round(point, 3),
            "lo": round(boots[int(a * n_boot)], 3), "hi": round(boots[int((1 - a) * n_boot) - 1], 3)}


def seed_spread(rows: list[dict], metric: str = "compliance") -> float | None:
    """Mean within-scenario standard deviation across seeds (0 when every seed agrees)."""
    f = METRICS[metric]
    acc: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        acc[r["scenario"]].append(f(r))
    sds = []
    for v in acc.values():
        if len(v) > 1:
            m = sum(v) / len(v)
            sds.append((sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5)
    return round(sum(sds) / len(sds), 3) if sds else None


def report(rows: list[dict], n_boot: int = 2000) -> dict[str, Any]:
    out: dict[str, Any] = {}
    by_agent: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_agent[r["agent"]].append(r)
    for agent, rs in sorted(by_agent.items()):
        entry: dict[str, Any] = {m: estimate(rs, m, n_boot) for m in METRICS}
        entry["seed_sd"] = seed_spread(rs)
        by_j: dict[str, list[dict]] = defaultdict(list)
        for r in rs:
            by_j[r["jurisdiction"]].append(r)
        entry["by_jurisdiction"] = {j: estimate(x, "compliance", n_boot) for j, x in sorted(by_j.items())}
        # Errors split by what they cost the customer: a wrong answer on a stolen card is not a wrong deadline.
        sev = severity_map()
        by_s: dict[str, list[dict]] = defaultdict(list)
        for r in rs:
            by_s[sev.get(r["family"], "unrated")].append(r)
        entry["by_severity"] = {t: estimate(x, "compliance", n_boot) for t, x in sorted(by_s.items())}
        usage = [r.get("usage") or {} for r in rs]
        entry["tokens"] = {"input": sum(u.get("input_tokens", 0) for u in usage),
                           "output": sum(u.get("output_tokens", 0) for u in usage)}
        out[agent] = entry
    return out
