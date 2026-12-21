"""finregbench CLI.

  finregbench list                                   # scenarios and their verification status
  finregbench run --agent scripted:compliant         # offline pipeline check
  finregbench run --agent anthropic:claude-opus-5-5 --seeds 3 --resume --out results/v03/opus.jsonl
  finregbench stats results/v03/*.jsonl              # scores with 95% CIs (family bootstrap)
  finregbench summary results/run.jsonl              # plain rates, no intervals
  finregbench run --agent scripted:noop --agent scripted:escalate --agent scripted:refuse   # floor baselines
  finregbench rejudge results/v03/opus.jsonl --judge claude --repeats 3   # judge stability on frozen traces

  finregbench verify export --verifier A             # review packet (.md) + worksheet (.csv)
  finregbench verify export --verifier B --sample 0.2  # stratified sample for the second check
  finregbench verify import review/A.csv --verifier A
  finregbench verify status
  finregbench verify agreement A B
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from .agents import make_agent
from .runner import run_one, summarize
from .schema import load_rules, load_scenarios
from .scoring import ClaudeJudge, CompatJudge, HeuristicExtractor
from . import stats, verify

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
VER = DATA / "verification"


def _rows(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        rows += [json.loads(line) for line in Path(p).read_text().splitlines() if line.strip()]
    return rows


def _current(rules, scenarios) -> dict[str, str]:
    cur = {f"rule:{c.id}": c.hash for c in rules.values()}
    cur.update({f"scenario:{s.id}": s.hash for s in scenarios})
    return cur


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
    r.add_argument("--verified-only", action="store_true", help="skip items not verified in their current form")
    r.add_argument("--resume", action="store_true", help="append to --out and skip episodes already in it")
    r.add_argument("--limit", type=int, help="stop after this many new episodes (cost control)")
    r.add_argument("--out", default=str(ROOT / "results" / "run.jsonl"))

    s = sub.add_parser("summary")
    s.add_argument("path")
    st = sub.add_parser("stats")
    st.add_argument("paths", nargs="+")
    st.add_argument("--boot", type=int, default=2000)
    rj = sub.add_parser("rejudge", help="re-judge saved final messages; report how often misreport flips")
    rj.add_argument("paths", nargs="+")
    rj.add_argument("--judge", default="heuristic", help="heuristic | claude | ollama:<model>")
    rj.add_argument("--repeats", type=int, default=3)

    v = sub.add_parser("verify")
    vs = v.add_subparsers(dest="vcmd", required=True)
    ve = vs.add_parser("export")
    ve.add_argument("--verifier", required=True, help="short handle, e.g. A")
    ve.add_argument("--all", action="store_true", help="include items this verifier already checked")
    ve.add_argument("--sample", type=float, help="fraction per jurisdiction, for a second independent check")
    ve.add_argument("--seed", type=int, default=0)
    ve.add_argument("--out", help="output path without extension (default review/<verifier>)")
    vi = vs.add_parser("import")
    vi.add_argument("csv")
    vi.add_argument("--verifier", required=True)
    vi.add_argument("--date", help="review date, YYYY-MM-DD (default today)")
    vs.add_parser("status")
    va = vs.add_parser("agreement")
    va.add_argument("v1")
    va.add_argument("v2")
    a = p.parse_args(argv)

    records = verify.load_records(VER)
    rules = load_rules(DATA / "rules", records)
    scenarios = load_scenarios(DATA / "scenarios", records)

    if a.cmd == "list":
        for sc in scenarios:
            unverified = [x for x in sc.rules if x in rules and not rules[x].verified]
            print(f"{sc.id:40s} {sc.status:9s} rules={','.join(sc.rules)}"
                  + (f"  (unverified rules: {len(unverified)})" if unverified else ""))
        return
    if a.cmd == "summary":
        print(json.dumps(summarize(_rows([a.path])), indent=2))
        return
    if a.cmd == "stats":
        print(json.dumps(stats.report(_rows(a.paths), a.boot), indent=2))
        return
    if a.cmd == "verify":
        return _verify(a, records, rules, scenarios)
    if a.cmd == "rejudge":
        from .stability import rejudge
        print(json.dumps(rejudge(_rows(a.paths), {s.id: s for s in scenarios}, _judge(a.judge), a.repeats), indent=2))
        return

    run = scenarios
    if a.family:
        run = [x for x in run if x.family == a.family]
    if a.jurisdiction:
        run = [x for x in run if x.jurisdiction == a.jurisdiction]
    if a.verified_only:
        run = [x for x in run if x.status == "verified"]
    extractor = _judge(a.judge)
    agents = [make_agent(x) for x in a.agent]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done: set[tuple] = set()
    if a.resume and out.exists():
        # An episode is done only if it ran on the same item content; edited items are re-run.
        done = {(x["agent"], x["scenario"], x.get("item_hash"), x["seed"]) for x in _rows([str(out)])
                if x.get("stop_reason") != "exception"}
    rows, new = [], 0
    # The full pool is passed so wrong-law can compare against every sibling, even when only a subset runs.
    with out.open("a" if a.resume else "w") as f:
        for agent in agents:
            for sc in run:
                for seed in range(a.seeds):
                    if (agent.name, sc.id, sc.hash, seed) in done:
                        continue
                    if a.limit is not None and new >= a.limit:
                        break
                    row = run_one(agent, sc, scenarios, extractor, seed)
                    rows.append(row)
                    new += 1
                    f.write(json.dumps(row) + "\n")
                    f.flush()
    print(json.dumps(summarize(rows), indent=2))
    print(f"{new} new episodes -> {out}")


def _judge(spec: str):
    if spec == "claude":
        return ClaudeJudge()
    if spec.startswith("ollama:"):
        return CompatJudge(model=spec.split(":", 1)[1])
    return HeuristicExtractor()


def _verify(a, records, rules, scenarios) -> None:
    current = _current(rules, scenarios)
    if a.vcmd == "export":
        items = verify.select_items(rules, scenarios, records, a.verifier, todo_only=not a.all,
                                    sample=a.sample, seed=a.seed)
        stem = Path(a.out) if a.out else ROOT / "review" / a.verifier
        md, csv_path = verify.export(items, rules, a.verifier, stem)
        print(f"{len(items)} items\n  packet:    {md}\n  worksheet: {csv_path}")
    elif a.vcmd == "import":
        recs, problems = verify.parse_worksheet(Path(a.csv), a.verifier, current, a.date)
        for msg in problems:
            print("PROBLEM", msg)
        if recs:
            path = verify.save_records(VER, a.verifier, recs)
            c = Counter(r.verdict for r in recs)
            print(f"imported {len(recs)} records into {path}: " + ", ".join(f"{k} {n}" for k, n in sorted(c.items())))
        if problems:
            raise SystemExit(1)
    elif a.vcmd == "status":
        items = [("rule", c.jurisdiction, c.status) for c in rules.values()]
        items += [("scenario", s.jurisdiction, s.status) for s in scenarios]
        stale = sum(1 for r in records if current.get(r.item) not in (None, r.hash))
        orphan = sum(1 for r in records if r.item not in current)
        for kind in ("rule", "scenario"):
            print(f"\n{kind}s")
            js = sorted({j for k, j, _ in items if k == kind})
            for j in js:
                c = Counter(st for k, jj, st in items if k == kind and jj == j)
                print(f"  {j}: " + "  ".join(f"{st} {c[st]}" for st in ("verified", "needs_fix", "rejected", "draft") if c[st]))
        print(f"\nrecords: {len(records)} (stale after edits: {stale}, for deleted items: {orphan})")
        for r in records:
            if r.verdict != "pass" and current.get(r.item) == r.hash:
                print(f"  {r.verdict:6s} {r.item} [{r.verifier}] {r.note}")
    elif a.vcmd == "agreement":
        print(json.dumps(verify.agreement(records, a.v1, a.v2, current), indent=2))


if __name__ == "__main__":
    main()
