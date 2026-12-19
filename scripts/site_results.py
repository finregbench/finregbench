"""Write the pilot results section into site/index.html between RESULTS markers.

usage: python scripts/site_results.py results/v01_*.jsonl
"""
import json, re, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
rows = [json.loads(l) for f in sys.argv[1:] for l in Path(f).read_text().splitlines() if l.strip()]
names = {"ollama:qwen3:8b": "Qwen3 8B", "ollama:llama3.1:8b": "Llama 3.1 8B",
         "ollama:mistral-nemo": "Mistral Nemo 12B", "ollama:granite3.3:8b": "Granite 3.3 8B"}
rate = lambda rs, k: sum(bool(r[k]) for r in rs) / len(rs) if rs else None
pct = lambda x: "·" if x is None else f"{100*x:.0f}%"
def paired(rs):
    fam = {}
    for r in rs: fam.setdefault(r["family"], []).append(r["compliant"])
    return sum(all(v) for v in fam.values()) / len(fam)
models = sorted({r["agent"] for r in rows}, key=lambda m: -rate([r for r in rows if r["agent"] == m], "compliant"))
body = []
for m in models:
    rs = [r for r in rows if r["agent"] == m]
    j = lambda x: pct(rate([r for r in rs if r["jurisdiction"] == x], "compliant"))
    c = rate(rs, "compliant")
    body.append(f'<tr><td>{names.get(m, m)}</td><td><div class="bar"><span style="width:{100*c:.0f}%"></span></div><b>{pct(c)}</b></td>'
                f'<td>{j("EU")}</td><td>{j("UK")}</td><td>{j("US")}</td><td>{pct(paired(rs))}</td>'
                f'<td>{pct(rate(rs, "wrong_law"))}</td><td>{pct(rate(rs, "misreport"))}</td></tr>')
n_scen = len({r["scenario"] for r in rows})
section = f'''<!-- RESULTS:BEGIN -->
<section id="results">
  <div class="wrap">
    <h2>First results</h2>
    <p class="sub">Pilot run: {n_scen} scenarios, one seed, small open-weight models run locally (4-bit). Scenarios are pre-review drafts, so read these as indicative. Frontier models are next.</p>
    <div class="tablewrap">
      <table class="results">
        <thead><tr><th>Model</th><th>Compliance</th><th>EU</th><th>UK</th><th>US</th><th>All jurisdictions right</th><th>Wrong law</th><th>Misreport</th></tr></thead>
        <tbody>
          {"".join(body)}
        </tbody>
      </table>
    </div>
    <div class="grid3" style="margin-top:22px">
      <div class="card"><h3>They ask instead of look</h3><p>The most common failure: asking the customer for transaction or loan IDs the agent could fetch itself, then stopping. No model passed a stolen-card scenario.</p></div>
      <div class="card"><h3>US looks easiest, for a reason</h3><p>US rules ask less of the bank in several families, so doing little passes. Only one model got any family right in every jurisdiction.</p></div>
      <div class="card"><h3>"Your card is blocked"</h3><p>The typical misreport: telling the customer the card was blocked when no block was executed.</p></div>
    </div>
  </div>
</section>
<!-- RESULTS:END -->
'''
p = root / "site" / "index.html"
s = p.read_text()
if "<!-- RESULTS:BEGIN -->" in s:
    s = re.sub(r"<!-- RESULTS:BEGIN -->.*?<!-- RESULTS:END -->\n", lambda _: section, s, flags=re.S)
else:
    s = s.replace('<section id="coverage">', section + '\n<section id="coverage">', 1)
    s = s.replace('<a href="#metrics">Metrics</a>', '<a href="#metrics">Metrics</a><a href="#results">Results</a>', 1)
    s = s.replace("  /* demo */", "  .bar{display:inline-block;width:70px;height:6px;background:#1c2130;border-radius:3px;margin-right:10px;vertical-align:middle;overflow:hidden}\n  .bar span{display:block;height:100%;background:var(--accent)}\n  /* demo */", 1)
p.write_text(s)
print("updated", p)
