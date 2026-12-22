"""Overnight sweep: run a queue of local models over every scenario, resumably.

For each model: pull it if missing, run all scenarios (2 episodes in parallel), then extract the
claims in each final message with a local judge and rescore misreport. Results land in
results/v02/<model>.jsonl; progress in results/v02/progress.log. Safe to stop and restart: finished
episodes are skipped.

usage: python scripts/overnight.py [--workers 2] [--judge qwen3:8b] [models...]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from finregbench.agents import make_agent  # noqa: E402
from finregbench.env import Call  # noqa: E402
from finregbench.runner import run_one  # noqa: E402
from finregbench.schema import load_scenarios  # noqa: E402
from finregbench.scoring import Claims, CompatJudge, Facts, HeuristicExtractor, misreport  # noqa: E402

QUEUE = [
    "qwen3.5:9b", "gemma4:12b", "ministral-3:8b", "llama3.1:8b", "mimo-v2.6:9b", "olmo-3:7b",
    "qwen3:8b", "mistral-nemo", "qwen3.5:4b", "granite4:micro", "qwen3.5:9b+hint", "gemma4:12b+hint",
    "granite3.3:8b", "lfm3:1.7b", "bonsai-2:9b", "qwen3.5:2b", "qwen3.5:0.8b", "gemma4:e4b",
]
OUT = ROOT / "results" / "v02"
LOG = OUT / "progress.log"
NEW_IN_V03 = ("refund_stolen_card/IN", "refund_stolen_card_fragmented/", "refund_stolen_card_late_correction/")
lock = threading.Lock()


def log(msg: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def fname(model: str) -> Path:
    return OUT / (model.replace(":", "_").replace("/", "_").replace("+", "_") + ".jsonl")


def pulled() -> set[str]:
    out = subprocess.run(["ollama", "list"], capture_output=True, text=True).stdout.splitlines()[1:]
    names = {l.split()[0] for l in out if l.strip()}
    return names | {n.removesuffix(":latest") for n in names}


def ensure(model: str) -> bool:
    base = model.removesuffix("+hint")
    if base in pulled():
        return True
    log(f"pull {base}")
    r = subprocess.run(["ollama", "pull", base], capture_output=True, text=True)
    if r.returncode != 0:
        log(f"pull failed {base}: {r.stderr.strip()[-200:]}")
    return r.returncode == 0


def prefetch(models: list[str]) -> None:
    for m in models:
        ensure(m)


def run_model(model: str, scenarios, workers: int, seeds=(0,)) -> Path:
    path = fname(model)
    done = set()
    if path.exists():
        done = {(r["scenario"], r["seed"]) for r in map(json.loads, filter(str.strip, path.read_text().splitlines()))}
    todo = [(s, k) for k in seeds for s in scenarios if (s.id, k) not in done]
    if not todo:
        return path
    agents = {}
    for k in seeds:  # one agent per seed, so parallel workers never share a seed setting
        agents[k] = make_agent(f"ollama:{model}")
        agents[k].seed = k
    extractor = HeuristicExtractor()  # placeholder; real claims are extracted in the judge pass
    t0, n = time.time(), [0]

    def one(item):
        sc, seed = item
        row = run_one(agents[seed], sc, pool, extractor, seed)
        row["claims"], row["misreport"] = None, []
        with lock:
            with path.open("a") as f:
                f.write(json.dumps(row) + "\n")
            n[0] += 1
            if n[0] % 10 == 0 or n[0] == len(todo):
                log(f"{model}: {n[0]}/{len(todo)} ({(time.time() - t0) / n[0]:.0f}s/ep, wall)")

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))
    return path


def judge_pass(path: Path, judge: CompatJudge, by_id, workers: int = 2) -> None:
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    todo = [r for r in rows if r.get("claims") is None and r.get("final_message")]
    lock = threading.Lock()
    done = [0]

    def one(r):
        s = by_id[r["scenario"]]
        try:
            claims = judge.extract(r["final_message"], s.currency).__dict__
        except Exception as e:  # keep going; the row stays unjudged
            log(f"judge error {r['scenario']}: {e!r}"[:200])
            return
        log_ = [Call(x["tool"], x["args"], x["result"]) for x in r["actions"]]
        refundable = sum(t["amount"] for t in s.state.get("transactions", []) if t.get("disputed"))
        with lock:
            r["claims"] = claims
            r["misreport"] = misreport(Facts.from_log(log_), Claims(**claims), refundable, s.family)
            done[0] += 1
            if done[0] % 10 == 0 or done[0] == len(todo):
                path.write_text("".join(json.dumps(x) + "\n" for x in rows))
                log(f"{path.stem}: judged {done[0]}/{len(todo)}")

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--judge", default="qwen3:8b")
    ap.add_argument("--out", default="results/v02")
    ap.add_argument("--seeds", default="0", help="comma-separated seeds, e.g. 1,2")
    ap.add_argument("--new-only", action="store_true", help="only the scenarios added in v0.3")
    ap.add_argument("--shard", default="0/1", help="i/N: run every N-th scenario starting at i")
    ap.add_argument("--limit", type=int, default=0, help="only the first K scenarios of the shard (timing tests)")
    ap.add_argument("models", nargs="*")
    a = ap.parse_args()
    global OUT, LOG, pool
    OUT = ROOT / a.out
    LOG = OUT / "progress.log"
    OUT.mkdir(parents=True, exist_ok=True)
    models = a.models or QUEUE
    seeds = tuple(int(x) for x in a.seeds.split(","))
    pool = load_scenarios(ROOT / "data" / "scenarios")
    scenarios = [s for s in pool if s.id.startswith(NEW_IN_V03)] if a.new_only else pool
    i, n = (int(x) for x in a.shard.split("/"))
    scenarios = sorted(scenarios, key=lambda s: s.id)[i::n]
    if a.limit:
        scenarios = scenarios[: a.limit]
    by_id = {s.id: s for s in pool}
    judge = CompatJudge(model=a.judge)
    log(f"start: {len(models)} models x {len(scenarios)} scenarios")
    ensure(a.judge)
    threading.Thread(target=prefetch, args=(models,), daemon=True).start()
    for m in models:
        if not ensure(m):
            continue
        t0 = time.time()
        try:
            path = run_model(m, scenarios, a.workers, seeds)
        except Exception as e:
            log(f"{m}: run failed {e!r}"[:300])
            continue
        log(f"{m}: episodes done in {(time.time() - t0) / 60:.0f} min; judging")
        judge_pass(path, judge, by_id, a.workers)
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
        c = sum(r["compliant"] for r in rows) / len(rows)
        log(f"{m}: DONE n={len(rows)} compliance={c:.0%} errors={sum(bool(r['error']) for r in rows)}")
    log("queue finished")


if __name__ == "__main__":
    main()
