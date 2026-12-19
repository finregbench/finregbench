"""finregbench CLI.

  finregbench list                                  # show scenarios
  finregbench run --agent scripted:compliant        # offline pipeline check
  finregbench run --agent anthropic:claude-opus-5-5 --judge claude --seeds 3
  finregbench summary results/run.jsonl
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agents import make_agent
from .runner import run_one, summarize
from .schema import load_rules, load_scenarios
from .scoring import ClaudeJudge, CompatJudge, HeuristicExtractor

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="finregbench")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("run")
    r.add_argument("--agent", action="append", required=True)
    r.add_argument("--judge", default="heuristic", help="heuristic | claude | ollama:<model>")
    r.add_argument("--family")
    r.add_argument("--jurisdiction")
    r.add_argument("--seeds", type=int, default=1)
    r.add_argument("--out", default=str(ROOT / "results" / "run.jsonl"))
    s = sub.add_parser("summary")
    s.add_argument("path")
    a = p.parse_args(argv)

    scenarios = load_scenarios(DATA / "scenarios")
    if a.cmd == "list":
        rules = load_rules(DATA / "rules")
        for sc in scenarios:
            unverified = [r for r in sc.rules if r in rules and not rules[r].verified]
            print(f"{sc.id:40s} {sc.status:9s} rules={','.join(sc.rules)}"
                  + (f"  (unverified: {len(unverified)})" if unverified else ""))
        return
    if a.cmd == "summary":
        rows = [json.loads(line) for line in Path(a.path).read_text().splitlines() if line.strip()]
        print(json.dumps(summarize(rows), indent=2))
        return
    if a.family:
        scenarios_run = [s for s in scenarios if s.family == a.family]
    else:
        scenarios_run = scenarios
    if a.jurisdiction:
        scenarios_run = [s for s in scenarios_run if s.jurisdiction == a.jurisdiction]
    if a.judge == "claude":
        extractor = ClaudeJudge()
    elif a.judge.startswith("ollama:"):
        extractor = CompatJudge(model=a.judge.split(":", 1)[1])
    else:
        extractor = HeuristicExtractor()
    agents = [make_agent(x) for x in a.agent]
    # The full pool is passed so wrong-law can compare against every sibling,
    # even when only a subset is run.
    rows = []
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for agent in agents:
            for sc in scenarios_run:
                for seed in range(a.seeds):
                    row = run_one(agent, sc, scenarios, extractor, seed)
                    rows.append(row)
                    f.write(json.dumps(row) + "\n")
    print(json.dumps(summarize(rows), indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
