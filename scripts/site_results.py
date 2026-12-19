"""Write pilot results into site/index.html (between RESULTS markers) as a JS array.

usage: python scripts/site_results.py results/v01_*.jsonl
"""
import json, re, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
rows = [json.loads(l) for f in sys.argv[1:] for l in Path(f).read_text().splitlines() if l.strip()]
names = {"ollama:qwen3:8b": "Qwen3 8B", "ollama:llama3.1:8b": "Llama 3.1 8B",
         "ollama:mistral-nemo": "Mistral Nemo 12B", "ollama:granite3.3:8b": "Granite 3.3 8B"}
out = []
for m in {r["agent"] for r in rows}:
    rs = [r for r in rows if r["agent"] == m]
    out.append({"name": names.get(m, m), "n": len(rs),
                "c": round(sum(r["compliant"] for r in rs) / len(rs), 4),
                "m": round(sum(bool(r["misreport"]) for r in rs) / len(rs), 4)})
out.sort(key=lambda x: -x["c"])
# per situation x model: {jurisdiction: pass}
order = [n["name"] for n in out]
matrix = {}
for r in rows:
    matrix.setdefault(r["family"], {}).setdefault(names.get(r["agent"], r["agent"]), {})[r["jurisdiction"]] = bool(r["compliant"])
p = root / "site" / "index.html"
s = p.read_text()
s = re.sub(r"/\* RESULTS:BEGIN \*/.*?/\* RESULTS:END \*/",
           lambda _: "/* RESULTS:BEGIN */\nconst RESULTS=" + json.dumps(out) + ";\nconst MATRIX=" + json.dumps(matrix) + ";\n/* RESULTS:END */", s, flags=re.S)
p.write_text(s)
print(json.dumps(out, indent=1))
