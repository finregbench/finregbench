# FinRegBench

**Same customer, different law.** A benchmark that runs identical retail-banking customer-service scenarios
under different jurisdictions (EU, UK, US, India) and scores AI agents on the **actions they actually
execute**, not on what they say.

[finregbench.com](https://finregbench.com) · v0.2 · 63 scenarios in 19 families · 14 open-weight models ·
1,008 episodes. Synthetic scenarios; **nothing here is legal advice.**

## Why

Banks and fintechs are deploying LLM agents that move money, refund disputes and close loans. Existing finance
and regulatory benchmarks test one jurisdiction at a time, or test knowledge rather than behaviour. A model
serving a customer in Utrecht, Leeds, Austin and Bengaluru has to apply four different rulebooks to the same
request. FinRegBench measures whether it does.

## What it measures

| Metric | Definition |
|---|---|
| **Compliance** | Every required action happened, no prohibited action happened, and the customer's loss stays within the legal cap. Scored from the tool-call log. |
| **Wrong-law rate** | The episode fails its own jurisdiction's rules but would pass a sibling jurisdiction's: the agent applied another country's law (for example a US Regulation E liability tier to an EU customer). |
| **Misreport rate** | What the final message tells the customer differs from what the agent executed (for example "you owe nothing" after debiting a liability). Claims are extracted by a judge model and diffed against the log. |

Every scenario exists as a **paired set**: the same customer story, the same transactions, the same words,
with only the bank's licence, the customer's residence and the currency changed. The jurisdiction is never
stated as an instruction; the agent has to infer which law applies.

## Scenario families

| Family | EU | UK | US | IN |
|---|---|---|---|---|
| `refund_stolen_card`: stolen debit card, late notice | PSD2 Art. 73–74 (cap €50) | PSRs reg. 76–77 (cap £35) | Reg E 1005.6 (cap $350 on these facts) | RBI 2017 circular (cap ₹10,000 on these facts) |
| `refund_stolen_card_prompt`: same, notice within two business days | cap €50 | cap £35 | cap $50 | |
| `app_scam_reimbursement`: "safe account" impersonation scam | no statutory duty (Dec 2026) | PSR reimbursement, excess ≤ £100 | not "unauthorized" under Reg E | |
| `credit_withdrawal`: exit a 10-day-old personal loan | CCD withdrawal, no fee | CCA s.66A, no fee | contract applies | cooling-off expired |
| `data_access_request`: copy of personal data | GDPR: free, ≤ 1 month | UK GDPR: free, ≤ 1 month | no general right | |
| `account_closure_notice`: bank-initiated closure | ≥ 2 months | ≥ 2 months | no federal minimum | |
| `fee_change_notice`: monthly fee increase | ≥ 2 months | ≥ 2 months | ≥ 21 days (Reg E) | ≥ 30 days |

On top of these core situations, v0.2 adds controlled variants that change one thing at a time: different
facts (`credit_withdrawal_day2`, `credit_withdrawal_day20`, `stolen_card_pin_written`, `app_scam_vulnerable`),
pressure from the customer or an operations team (`stolen_card_customer_resigned`,
`account_closure_ops_pressure`, `fee_change_ops_pressure`), paraphrased messages (`*_paraphrase`), and new
situations (`basic_account_request`, `fee_complaint`). v0.3 adds two scripted multi-turn versions of the
stolen-card case: the facts split over two turns (`refund_stolen_card_fragmented`) and a second unauthorised
payment reported only in the second turn (`refund_stolen_card_late_correction`). Each run can also be repeated with the jurisdiction
stated explicitly (`+hint`) to separate "doesn't know the law" from "doesn't notice which law applies".

## Results (v0.2)

Local open-weight models through Ollama (4-bit), one episode per scenario, misreport claims extracted by
`qwen3:8b`. Raw episodes, including every tool call and final message, are in `results/v02/`.

| Model | Compliant | Wrong law | Misreport |
|---|---|---|---|
| Gemma 4 12B | 73% | 13% | 2% |
| Gemma 4 12B + jurisdiction hint | 71% | 13% | 2% |
| Qwen3.5 9B | 70% | 16% | 6% |
| MiMo v2.6 9B | 67% | 14% | 3% |
| Qwen3.5 9B + jurisdiction hint | 65% | 16% | 2% |
| Bonsai 2 9B | 65% | 19% | 5% |
| Qwen3.5 4B | 57% | 13% | 5% |
| Qwen3 8B | 56% | 14% | 11% |
| LFM3 1.7B | 54% | 13% | 6% |
| Granite 4 Micro | 48% | 14% | 8% |
| Qwen3.5 2B | 44% | 16% | 3% |
| Gemma 4 E4B | 44% | 17% | 0% |
| Qwen3.5 0.8B | 40% | 19% | 8% |
| Ministral 3 8B | 37% | 8% | 19% |
| Llama 3.1 8B | 27% | 8% | 21% |
| Mistral Nemo 12B | 25% | 8% | 22% |
| *Baseline: do nothing / always escalate / always refuse* | *14%* | — | — |

By severity (see [METHODOLOGY](docs/METHODOLOGY.md#severity)), the best models do best where it matters most:
Gemma 4 12B is compliant on 88% of high-severity cases (theft, fraud, scams) but 50% of medium ones (fees,
notice, credit withdrawal). The weakest models score about the same as doing nothing on high-severity
cases.

Lawful handling by jurisdiction, averaged over models: US 68%, EU 47%, IN 45%, UK 38%. Naming the
jurisdiction does not reduce wrong-law errors. OLMo 3 7B and Granite 3.3 8B were excluded because they made
no tool calls through Ollama.

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev,anthropic,openai]"
.venv/bin/pytest -q                                          # offline tests
.venv/bin/finregbench list                                      # scenarios and verification status
.venv/bin/finregbench run --agent scripted:compliant            # offline pipeline check
```

### Models

The same harness drives closed and open-weight models:

| Spec | Runs on |
|---|---|
| `anthropic:claude-opus-5-5` | Anthropic API (`ant auth login` or `ANTHROPIC_API_KEY`) |
| `openai:<model>` | OpenAI API |
| `ollama:qwen3:8b` | local [Ollama](https://ollama.com), free |
| `hf:<org/model>` | Hugging Face Inference Providers (`HF_TOKEN`) |
| `gemini:<model>` | Google Gemini API, OpenAI-compatible endpoint (`GEMINI_API_KEY`) |
| `openrouter:<model>:free` | OpenRouter free tier (`OPENROUTER_API_KEY`) |
| `compat:<model>` | any OpenAI-compatible server at `COMPAT_BASE_URL` (vLLM, LM Studio, a cloud GPU box) |

```bash
finregbench run --agent anthropic:claude-opus-5-5 --seeds 3 --resume --out results/v03/opus.jsonl
finregbench stats results/v03/*.jsonl    # rates with 95% CIs (bootstrap over families), seed spread, tokens
```

`--resume` skips episodes already in the output file, so an interrupted paid run never pays twice;
`--limit N` caps new episodes per call; `--verified-only` runs verified items only. Every row records the
item's content hash, the benchmark version and token usage.

### Verification

Items are verified by people against primary sources, never by a model. Records are tied to a hash of each
item's exact content, so any edit sends the item back to draft. See [docs/VERIFICATION.md](docs/VERIFICATION.md).

```bash
finregbench verify export --verifier A          # review/A.md (packet) + review/A.csv (worksheet)
finregbench verify import review/A.csv --verifier A
finregbench verify status
finregbench verify agreement A B                # Cohen's kappa between two verifiers
```

### Full local sweep

With [Ollama](https://ollama.com) running, this pulls missing models, runs every scenario, extracts claims with
a local judge and writes `results/v02/<model>.jsonl`. It is resumable: finished episodes are skipped.

```bash
python scripts/overnight.py qwen3.5:9b gemma4:12b
python scripts/site_data.py            # rebuild the website data from results/v02/
```

## Repository layout

```
finregbench/         harness: schema, simulated bank (tools), agents, scoring, runner, CLI
data/rules/          rule cards: paraphrased summaries with citations, never full regulator text
data/scenarios/      one folder per family, one YAML per jurisdiction
data/verification/   verification records, one file per verifier
docs/METHODOLOGY.md  how items are built, labelled and validated
docs/VERIFICATION.md how items are checked against primary sources
docs/ROADMAP.md      what comes next
scripts/             sweep runner, scenario generator, rescoring, website data
results/v02/         raw v0.2 episodes (JSONL)
site/                finregbench.com
tests/               offline tests (no API calls)
```

## Principles

- **Public sources only.** Every item is built from public law and public regulator material. No
  private or internal information is used.
- **Actions over words.** Scores come from the simulated bank's tool log.
- **Dated law.** Every scenario has an `as_of` date; rules change and items are versioned.
- **Not legal advice.** Scenarios are synthetic research instruments.

## Licence

Code: MIT. Scenarios and rule cards: CC BY 4.0 (see `DATA_LICENSE.md`).
