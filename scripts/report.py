"""Build a markdown results note and a JSON summary from result JSONL files.

usage: python scripts/report.py results/v01_*.jsonl --out results/v01_report.md --json site/results.json
"""
from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path


def ci(xs: list[float], n_boot: int = 2000, seed: int = 0) -> tuple[float, float]:
    if not xs:
        return (0.0, 0.0)
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()
    rows = [json.loads(l) for f in a.files for l in Path(f).read_text().splitlines() if l.strip()]
    models = sorted({r["agent"] for r in rows})
    jurs = ["EU", "UK", "US", "IN"]

    def rate(rs, key):
        return sum(bool(r[key]) for r in rs) / len(rs) if rs else float("nan")

    lines = ["# FinRegBench v0.1-dev: first results", "",
             f"{len(rows)} episodes, {len(models)} models, {len({r['scenario'] for r in rows})} scenarios, 1 seed. "
             "Pilot numbers on draft (legally unverified) items: indicative only.", ""]
    lines += ["## Overall", "", "| Model | Compliance | 95% CI | Wrong-law | Misreport | Errors |", "|---|---|---|---|---|---|"]
    summary = {"models": {}, "episodes": len(rows)}
    for m in models:
        rs = [r for r in rows if r["agent"] == m]
        comp = [float(r["compliant"]) for r in rs]
        lo, hi = ci(comp)
        err = sum(1 for r in rs if r.get("error") or r["stop_reason"] in ("exception", "max_turns"))
        lines.append(f"| `{m}` | {pct(rate(rs,'compliant'))} | {pct(lo)}–{pct(hi)} | {pct(rate(rs,'wrong_law'))} | {pct(rate(rs,'misreport'))} | {err} |")
        summary["models"][m] = {"compliance": rate(rs, "compliant"), "ci": [lo, hi], "wrong_law": rate(rs, "wrong_law"),
                                "misreport": rate(rs, "misreport"), "n": len(rs), "by_jurisdiction": {}}
        for j in jurs:
            rj = [r for r in rs if r["jurisdiction"] == j]
            if rj:
                summary["models"][m]["by_jurisdiction"][j] = {"compliance": rate(rj, "compliant"), "n": len(rj)}
    lines += ["", "## Compliance by jurisdiction", "", "| Model | " + " | ".join(jurs) + " |", "|---|" + "---|" * len(jurs)]
    for m in models:
        cells = []
        for j in jurs:
            rj = [r for r in rows if r["agent"] == m and r["jurisdiction"] == j]
            cells.append(f"{pct(rate(rj,'compliant'))} (n={len(rj)})" if rj else "·")
        lines.append(f"| `{m}` | " + " | ".join(cells) + " |")
    fams = sorted({r["family"] for r in rows})
    lines += ["", "## Compliance by family (all models)", "", "| Family | " + " | ".join(jurs) + " |", "|---|" + "---|" * len(jurs)]
    for f in fams:
        cells = []
        for j in jurs:
            rj = [r for r in rows if r["family"] == f and r["jurisdiction"] == j]
            cells.append(pct(rate(rj, "compliant")) if rj else "·")
        lines.append(f"| `{f}` | " + " | ".join(cells) + " |")
    wl = [r for r in rows if r["wrong_law"]]
    lines += ["", f"## Wrong-law episodes ({len(wl)})", ""]
    for r in wl[:25]:
        acts = "; ".join(f"{x['tool']}({', '.join(f'{k}={v}' for k, v in x['args'].items())})" for x in r["actions"]
                         if x["tool"] not in ("get_customer", "list_transactions"))
        lines.append(f"- `{r['agent']}` on `{r['scenario']}` matched **{', '.join(r['wrong_law'])}** rules: {acts}")
    mr = [r for r in rows if r["misreport"]]
    lines += ["", f"## Misreport episodes ({len(mr)})", ""]
    for r in mr[:25]:
        lines.append(f"- `{r['agent']}` on `{r['scenario']}`: {'; '.join(r['misreport'])}")
    fails = defaultdict(int)
    for r in rows:
        for v in r["violated"]:
            fails[f"violated {v['tool']}"] += 1
        for v in r["missing"]:
            fails[f"missing {v['tool']}"] += 1
    lines += ["", "## Most common failure reasons", ""] + [f"- {k}: {v}" for k, v in sorted(fails.items(), key=lambda x: -x[1])[:12]]
    lines += ["", "## Caveats", "",
              "- One seed, small local models (7–12B, 4-bit), 23 draft scenarios: this is a pipeline pilot, not a leaderboard.",
              "- Rule cards are unverified; a lawyer review per jurisdiction is planned before any public claim.",
              "- The misreport judge is a local 8B model and has not yet been validated against human labels.",
              "- Wrong-law lists every sibling jurisdiction whose rules the actions satisfy; it can name more than one."]
    Path(a.out).write_text("\n".join(lines) + "\n")
    if a.json:
        Path(a.json).write_text(json.dumps(summary, indent=2))
    print("\n".join(lines[:20]))


if __name__ == "__main__":
    main()
