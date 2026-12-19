# CrossLaw-Bench

**Same customer, different law.** A benchmark that runs identical neobank customer-service scenarios under
different jurisdictions (EU, UK, US, India, more to come) and scores AI agents on the **actions they actually
execute**, not on what they say.

> Status: early skeleton (v0.0.1). Seven seed scenarios in two families; every rule card is marked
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

## Scenario families (seed)

| Family | EU | UK | US | IN |
|---|---|---|---|---|
| `refund_stolen_card`: stolen debit card, two unauthorised payments, late notice | PSD2 Art. 73–74 (cap €50) | PSRs 2017 reg. 76–77 (cap £35) | Reg E 1005.6 (cap $350 on these facts) | planned |
| `credit_withdrawal`: customer wants out of a 10-day-old personal loan | CCD withdrawal, no fee | CCA s.66A, no fee | no statutory right; contract applies | cooling-off expired; contract applies |

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev,anthropic,openai]"
.venv/bin/pytest -q                                          # offline tests
.venv/bin/crosslaw list                                      # scenarios and rule status
.venv/bin/crosslaw run --agent scripted:compliant            # offline pipeline check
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
crosslaw run --agent ollama:qwen3:8b --agent anthropic:claude-opus-5-5 --judge claude --seeds 3
crosslaw summary results/run.jsonl
```

## Repository layout

```
crosslaw/            harness: schema, simulated bank (tools), agents, scoring, runner, CLI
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
