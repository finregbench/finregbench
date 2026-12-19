"""Recompute wrong_law in result files in place from their logged actions (after a scoring change)."""
import json, sys
from pathlib import Path
from finregbench.env import Call
from finregbench.schema import load_scenarios
from finregbench.scoring import wrong_law

pool = load_scenarios(Path(__file__).resolve().parent.parent / "data" / "scenarios")
by_id = {s.id: s for s in pool}
for f in sys.argv[1:]:
    rows = [json.loads(l) for l in Path(f).read_text().splitlines() if l.strip()]
    for r in rows:
        log = [Call(a["tool"], a["args"], a["result"]) for a in r["actions"]]
        r["wrong_law"] = wrong_law(log, by_id[r["scenario"]], pool)
    Path(f).write_text("".join(json.dumps(r) + "\n" for r in rows))
