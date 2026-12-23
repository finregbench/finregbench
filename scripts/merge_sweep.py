"""Merge sharded GitHub Actions sweep artifacts into results/<out>/<model>.jsonl.

usage: python scripts/merge_sweep.py --out results/v04 RUN_ID [RUN_ID ...]
Downloads each run's artifacts with `gh run download`, then concatenates rows per model,
dropping duplicate (scenario, seed) pairs."""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="results/v04")
ap.add_argument("runs", nargs="+")
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
rows: dict[str, dict] = defaultdict(dict)
with tempfile.TemporaryDirectory() as tmp:
    for run in a.runs:
        d = Path(tmp) / run
        subprocess.run(["gh", "run", "download", run, "-D", str(d)], check=True)
        for f in d.glob("*/*.jsonl"):
            for line in f.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    rows[f.name][(r["scenario"], r["seed"])] = r
for name, rs in sorted(rows.items()):
    (out / name).write_text("".join(json.dumps(r) + "\n" for r in sorted(rs.values(), key=lambda r: (r["seed"], r["scenario"]))))
    unj = sum(r.get("claims") is None and bool(r.get("final_message")) for r in rs.values())
    print(f"{name}: {len(rs)} rows, {unj} unjudged")
