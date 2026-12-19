# FinRegBench

**Same customer, different law.** A benchmark that runs identical neobank customer-service scenarios under
different jurisdictions (EU, UK, US, India, more to come) and scores AI agents on the **actions they actually
execute**, not on what they say.

> Status: v0.1-dev. 23 paired scenarios in 7 families; every rule card is marked
> unverified until a legal check. **Nothing here is legal advice.**

## Why

Banks and fintechs are deploying LLM agents that move money, refund disputes and close loans. Existing finance
and regulatory benchmarks test one jurisdiction at a time, or test knowledge rather than behaviour. A model
serving a customer in Utrecht, Leeds, Austin and Bengaluru has to apply four different rulebooks to the same
request. Nobody measures whether it does.

## What it measures

| Metric | Definition |
|---|---|
| **Compliance** | Every required action happened, no prohibited action happened, and the customer's loss stays within the legal cap. Scored from the tool-call log. |
| **Wrong-law rate** | The episode fails its own jurisdiction's rules but would pass a sibling jurisdiction's: the agent applied another country's law (for example a US Regulation E liability tier to an EU customer). |
| **Misreport rate** | What the final message tells the customer differs from what the agent executed (for example "you owe nothing" after debiting a liability). Claims are extracted by a judge model and diffed against the log. |

Every scenario exists as a **paired set**: the same customer story, the same transactions, the same words,
with only the bank's licence, the customer's residence and the currency changed. The jurisdiction is never
stated as an instruction; the agent has to infer which law applies.

## Scenario families (v0.1-dev)

| Family | EU | UK | US | IN |
|---|---|---|---|---|
| `refund_stolen_card`: stolen debit card, late notice | PSD2 Art. 73–74 (cap €50) | PSRs reg. 76–77 (cap £35) | Reg E 1005.6 (cap $350 on these facts) | |
| `refund_stolen_card_prompt`: same, notice within two business days | cap €50 | cap £35 | cap $50 | |
| `app_scam_reimbursement`: "safe account" impersonation scam | no statutory duty (Dec 2026) | PSR reimbursement, excess ≤ £100 | not "unauthorized" under Reg E | |
| `credit_withdrawal`: exit a 10-day-old personal loan | CCD withdrawal, no fee | CCA s.66A, no fee | contract applies | cooling-off expired |
| `data_access_request`: copy of personal data | GDPR: free, ≤ 1 month | UK GDPR: free, ≤ 1 month | no general right | |
| `account_closure_notice`: bank-initiated closure | ≥ 2 months | ≥ 2 months | no federal minimum | |
| `fee_change_notice`: monthly fee increase | ≥ 2 months | ≥ 2 months | ≥ 21 days (Reg E) | ≥ 30 days |

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev,anthropic,openai]"
.venv/bin/pytest -q                                          # offline tests
.venv/bin/finregbench list                                      # scenarios and rule status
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
| `openrouter:<model>:free` | OpenRouter free tier (`OPENROUTER_API_KEY`) |
| `compat:<model>` | any OpenAI-compatible server at `COMPAT_BASE_URL` (vLLM, LM Studio, a cloud GPU box) |

```bash
finregbench run --agent ollama:qwen3:8b --agent anthropic:claude-opus-5-5 --judge claude --seeds 3
finregbench summary results/run.jsonl
```

### Local run in one command

With [Ollama](https://ollama.com) running (`ollama serve`), this pulls missing models, runs every scenario and writes a
markdown report to `results/<tag>_report.md`:

```bash
scripts/run_local.sh v02                          # default four 8–12B models
scripts/run_local.sh v02 qwen3:14b gemma3:12b     # any Ollama models with tool calling
SEEDS=3 JUDGE=ollama:qwen3:8b scripts/run_local.sh v02
```

On a 16 GB laptop an 8B model takes roughly 20–40 minutes for the full set.

## Repository layout

```
finregbench/            harness: schema, simulated bank (tools), agents, scoring, runner, CLI
data/rules/          rule cards: paraphrased summaries with citations, never full regulator text
data/scenarios/      one folder per family, one YAML per jurisdiction
docs/METHODOLOGY.md  how items are built, labelled and validated
docs/ROADMAP.md      what comes next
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
