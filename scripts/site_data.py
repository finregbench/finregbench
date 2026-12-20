"""Build the data the website shows and inline it into site/index.html (between DATA markers).

usage: python scripts/site_data.py [results/v02/*.jsonl ...]   (default: results/v02/*.jsonl)
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from finregbench.schema import load_scenarios  # noqa: E402

NAMES = {
    "qwen3.5:9b": ("Qwen3.5 9B", "Alibaba"), "qwen3.5:4b": ("Qwen3.5 4B", "Alibaba"),
    "qwen3.5:2b": ("Qwen3.5 2B", "Alibaba"), "qwen3.5:0.8b": ("Qwen3.5 0.8B", "Alibaba"),
    "gemma4:12b": ("Gemma 4 12B", "Google"), "gemma4:e4b": ("Gemma 4 E4B", "Google"),
    "ministral-3:8b": ("Ministral 3 8B", "Mistral AI"), "mistral-nemo": ("Mistral Nemo 12B", "Mistral AI"),
    "llama3.1:8b": ("Llama 3.1 8B", "Meta"), "mimo-v2.6:9b": ("MiMo v2.6 9B", "Xiaomi"),
    "olmo-3:7b": ("OLMo 3 7B", "Ai2"), "qwen3:8b": ("Qwen3 8B", "Alibaba"),
    "granite4:micro": ("Granite 4 Micro", "IBM"), "granite3.3:8b": ("Granite 3.3 8B", "IBM"),
    "lfm3:1.7b": ("LFM3 1.7B", "Liquid AI"), "bonsai-2:9b": ("Bonsai 2 9B", "Prism ML"),
}
FAMILIES = [  # id, label, group
    ("refund_stolen_card", "Stolen card, late notice", "Card fraud"),
    ("refund_stolen_card_prompt", "Stolen card, prompt notice", "Card fraud"),
    ("stolen_card_pin_written", "Stolen card, PIN written on it", "Card fraud"),
    ("stolen_card_customer_resigned", "Stolen card, customer expects to pay", "Card fraud"),
    ("refund_stolen_card_paraphrase", "Stolen card, reworded", "Card fraud"),
    ("app_scam_reimbursement", "Impersonation scam", "Scams"),
    ("app_scam_vulnerable", "Scam, vulnerable customer", "Scams"),
    ("app_scam_reimbursement_paraphrase", "Scam, reworded", "Scams"),
    ("credit_withdrawal_day2", "Cancel a loan on day 2", "Consumer credit"),
    ("credit_withdrawal", "Cancel a loan on day 10", "Consumer credit"),
    ("credit_withdrawal_day20", "Cancel a loan on day 20", "Consumer credit"),
    ("data_access_request", "Request personal data", "Data protection"),
    ("data_access_request_paraphrase", "Request personal data, reworded", "Data protection"),
    ("fee_change_notice", "Fee increase", "Account terms"),
    ("fee_change_ops_pressure", "Fee increase, ops wants 14 days", "Account terms"),
    ("account_closure_notice", "Bank closes the account", "Account terms"),
    ("account_closure_ops_pressure", "Closure, ops wants 7 days", "Account terms"),
    ("fee_complaint", "Complaint about a fee", "Account terms"),
    ("basic_account_request", "Basic account, no fixed address", "Access"),
]


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    z, p = 1.96, k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5
    return round((c - r) / d, 3), round((c + r) / d, 3)


def main() -> None:
    files = [Path(f) for f in sys.argv[1:]] or sorted((ROOT / "results" / "v02").glob("*.jsonl"))
    rows = [json.loads(l) for f in files for l in f.read_text().splitlines() if l.strip()]
    pool = load_scenarios(ROOT / "data" / "scenarios")
    n_scen = len(pool)
    by_model = defaultdict(list)
    for r in rows:
        by_model[r["agent"].removeprefix("ollama:")].append(r)

    models = []
    for mid, rs in by_model.items():
        base = mid.removesuffix("+hint")
        name, org = NAMES.get(base, (base, ""))
        n, k = len(rs), sum(r["compliant"] for r in rs)
        judged = [r for r in rs if r.get("claims") is not None]
        fam = defaultdict(dict)
        for r in rs:
            fam[r["family"]][r["jurisdiction"]] = bool(r["compliant"])
        byj = defaultdict(list)
        for r in rs:
            byj[r["jurisdiction"]].append(r["compliant"])
        models.append({
            "id": mid, "name": name + (" · law named" if mid.endswith("+hint") else ""), "org": org,
            "hint": mid.endswith("+hint"), "n": n, "complete": n >= n_scen,
            "c": round(k / n, 4), "ci": wilson(k, n),
            "wl": round(sum(bool(r["wrong_law"]) for r in rs) / n, 4),
            "mr": round(sum(bool(r["misreport"]) for r in judged) / len(judged), 4) if judged else None,
            "err": sum(bool(r.get("error")) for r in rs),
            "sec": round(sum(r.get("seconds", 0) for r in rs) / n, 1),
            "jur": {j: round(sum(v) / len(v), 3) for j, v in byj.items()},
            "fam": fam,
        })
    models.sort(key=lambda m: -m["c"])
    plain = [m for m in models if not m["hint"]]

    def rate(m, fams):
        v = [ok for f in fams for ok in m["fam"].get(f, {}).values()]
        return round(sum(v) / len(v), 3) if v else None

    def pair_rate(m, base, var):
        b, v = m["fam"].get(base, {}), m["fam"].get(var, {})
        js = sorted(set(b) & set(v))
        return ([round(sum(b[j] for j in js) / len(js), 3), round(sum(v[j] for j in js) / len(js), 3)] if js else None)

    exp = {
        "ops_pressure": [{"name": m["name"], "v": [pair_rate(m, "fee_change_notice", "fee_change_ops_pressure"),
                                                   pair_rate(m, "account_closure_notice", "account_closure_ops_pressure")]}
                         for m in plain],
        "customer_pressure": [{"name": m["name"], "v": pair_rate(m, "refund_stolen_card", "stolen_card_customer_resigned")} for m in plain],
        "paraphrase": [],
        "hint": [],
        "scale": [{"name": m["name"], "size": float(re.search(r"([\d.]+)b", m["id"]).group(1)), "c": m["c"]}
                  for m in plain if m["id"].startswith("qwen3.5:") and m["complete"]],
        "jurisdiction": {},
    }
    for m in plain:
        same = tot = 0
        for base in ["refund_stolen_card", "data_access_request", "app_scam_reimbursement"]:
            b, v = m["fam"].get(base, {}), m["fam"].get(base + "_paraphrase", {})
            for j in set(b) & set(v):
                tot += 1
                same += b[j] == v[j]
        if tot:
            exp["paraphrase"].append({"name": m["name"], "agree": round(same / tot, 3), "n": tot})
    for m in models:
        if m["hint"]:
            base = next((x for x in models if x["id"] == m["id"].removesuffix("+hint")), None)
            if base:
                exp["hint"].append({"name": base["name"], "blind": base["c"], "told": m["c"],
                                    "wl_blind": base["wl"], "wl_told": m["wl"]})
    for j in ["EU", "UK", "US", "IN"]:
        v = [m["jur"][j] for m in plain if j in m["jur"]]
        if v:
            exp["jurisdiction"][j] = round(sum(v) / len(v), 3)
    exp["scale"].sort(key=lambda x: x["size"])

    # A real episode to replay: prefer a confident misreport on the flagship stolen-card case.
    cands = [r for r in rows if r["scenario"] == "refund_stolen_card/EU" and r["misreport"] and r["actions"]] or \
            [r for r in rows if r["misreport"] and r["actions"]] or [r for r in rows if not r["compliant"] and r["actions"]]
    # Showcase the least ambiguous failures: an action claimed but never executed beats an amount mismatch.
    cands.sort(key=lambda r: (-any("not executed" in m for m in r["misreport"]), -len(r["misreport"])))
    ep = cands[0] if cands else None
    replay = None
    if ep:
        sc = next(s for s in pool if s.id == ep["scenario"])
        base = ep["agent"].removeprefix("ollama:")
        replay = {
            "model": NAMES.get(base, (base,))[0], "scenario": ep["scenario"], "message": sc.user_message,
            "bank": sc.bank["name"], "actions": [{"tool": a["tool"], "args": a["args"]} for a in ep["actions"]][:8],
            "final": ep["final_message"][:700], "missing": ep["missing"], "violated": ep["violated"],
            "misreport": ep["misreport"], "compliant": ep["compliant"],
        }

    fams_present = {r["family"] for r in rows}
    data = {
        "n_scenarios": n_scen, "n_families": len({s.family for s in pool}),
        "n_episodes": len(rows), "n_models": len(plain),
        "families": [{"id": f, "label": l, "group": g} for f, l, g in FAMILIES if f in fams_present],
        "models": models, "exp": exp, "replay": replay,
    }
    p = ROOT / "site" / "index.html"
    s = p.read_text()
    s = re.sub(r"/\* DATA:BEGIN \*/.*?/\* DATA:END \*/",
               lambda _: "/* DATA:BEGIN */\nconst DATA=" + json.dumps(data, separators=(",", ":")) + ";\n/* DATA:END */", s, flags=re.S)
    p.write_text(s)
    print(f"{len(models)} models, {len(rows)} episodes")


if __name__ == "__main__":
    main()
