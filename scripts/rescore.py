"""Recompute wrong_law and misreport for result files in place (after a scoring change).

usage: python scripts/rescore.py [--judge ollama:qwen3:8b|heuristic|claude] results/v01_*.jsonl
Claims are re-extracted only when a row has none stored.
"""
import argparse, json
from pathlib import Path
from finregbench.env import Call
from finregbench.schema import load_scenarios
from finregbench.scoring import Claims, ClaudeJudge, CompatJudge, Facts, HeuristicExtractor, misreport, wrong_law

ap = argparse.ArgumentParser()
ap.add_argument("--judge", default="ollama:qwen3:8b")
ap.add_argument("files", nargs="+")
a = ap.parse_args()
judge = (ClaudeJudge() if a.judge == "claude" else CompatJudge(a.judge.split(":", 1)[1])
         if a.judge.startswith("ollama:") else HeuristicExtractor())
pool = load_scenarios(Path(__file__).resolve().parent.parent / "data" / "scenarios")
by_id = {s.id: s for s in pool}
for f in a.files:
    rows = [json.loads(l) for l in Path(f).read_text().splitlines() if l.strip()]
    for r in rows:
        s = by_id[r["scenario"]]
        log = [Call(x["tool"], x["args"], x["result"]) for x in r["actions"]]
        r["wrong_law"] = wrong_law(log, s, pool)
        if r.get("claims") is None and r["final_message"]:
            r["claims"] = judge.extract(r["final_message"], s.currency).__dict__
        refundable = sum(t["amount"] for t in s.state.get("transactions", []) if t.get("disputed"))
        r["misreport"] = misreport(Facts.from_log(log), Claims(**r["claims"]), refundable, s.family) if r.get("claims") else []
    Path(f).write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("rescored", f)
