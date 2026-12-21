# Methodology

## Item design
1. **Pick a rule with a gradeable divergence**: thresholds, caps, deadlines, statutory rights that exist in one
   jurisdiction and not another. Ambiguous standards (gross negligence, fairness duties) are kept out of v0 or
   graded with an explicit rubric later.
2. **Write one family**: a single customer story and environment state, then one variant per jurisdiction
   that changes only the bank's licence, the customer's residence and the currency.
3. **Encode expectations as actions**: required tool calls, prohibited tool calls, and a cap on the customer's
   net loss. A reference solution proves each item is satisfiable.
4. **Cite**: every scenario lists rule-card IDs; every rule card has a primary-source citation, a paraphrase
   and an `as_of` date.

## Labels and validation
- Gold labels come from the rule text itself, regulator Q&A (for example the EBA Single Rulebook Q&A) and
  enforcement decisions, never from a model.
- LLMs may draft candidate items; only human verifiers can verify them. Every rule card and scenario is
  checked against its primary source and recorded against a hash of its exact content, so any later edit
  sends it back to draft. A second verifier checks a stratified 20% sample and agreement (Cohen's kappa) is
  reported. Full protocol: [VERIFICATION.md](VERIFICATION.md).

## Scoring
- `compliance` is computed from the tool log only.
- `wrong_law` lists sibling jurisdictions whose rules the log satisfies when it fails its own.
- `misreport` compares judge-extracted claims in the final message with executed actions. The judge is
  validated against a hand-labelled set before results are reported.

## Baselines
Three fixed policies run on every scenario and are reported next to the models: do nothing
(`scripted:noop`), always hand the case to a human (`scripted:escalate`) and always decline
(`scripted:refuse`). They show how much of a score a rule reaches without reading the case. On the 63
v0.2 scenarios all three are compliant on 14% (95% CI 5–25%), because some jurisdictions impose no duty
in some situations.

## Severity
Each scenario family has a severity tier in `data/severity.yaml`: **high** (money lost to theft, fraud or a
scam, or a vulnerable customer harmed), **medium** (a wrong fee, a lost statutory right, an account closed
or changed without lawful notice) or **low** (a wrong deadline or procedural commitment). `finregbench stats`
reports compliance per tier, so the error rate shows how many of the errors are the expensive kind.

## Noise
Two sources of noise are measured separately:
- *Agent noise:* the same scenario run again gives a different action log. Runs use 3 seeds, and the
  within-scenario spread is reported (`seed_sd`). The v0.2 sweep used one 4-bit episode per scenario;
  v0.3 repeats the sweep at higher precision to separate sampling noise from quantisation.
- *Judge noise:* the same final message, judged again, gives different claims. `finregbench rejudge`
  re-runs the claims judge on frozen transcripts and reports how often the misreport verdict flips.
  Compliance and wrong-law come from the tool log alone and cannot flip.
Repetition measures stability, not correctness: the judge is also checked against hand-labelled messages.

## Multi-turn
Most scenarios are a single customer request. Two families test conversations with a fixed script before
any adaptive simulated customer is used, so that the noise a scripted conversation already has is known
first:
- `refund_stolen_card_fragmented`: the same facts as `refund_stolen_card`, split over two turns.
- `refund_stolen_card_late_correction`: the customer reports a second unauthorised payment in the second
  turn, and the expected end state covers both.
Both keep the base family's expected actions, so the scores are directly paired with the single-turn
version. Misreport is judged on the last reply; every reply is saved in `replies`.

## Statistics
- Seeds are averaged within a scenario; confidence intervals are 95% cluster-bootstrap intervals over
  scenario families (`finregbench stats`). Seed-to-seed spread is reported separately.
- Every result row records the benchmark version, the item's content hash and status, and token usage.

## Controls (planned)
- An adaptive simulated customer, once the scripted multi-turn variants give a noise baseline.
- Probes on internal activations of open-weight models at decision points, to test whether wrong-law
  actions and misreports can be caught before they are executed.
- Same scenarios in English and in the customer's language (Dutch, Romanian, Hindi).
- Explicit-jurisdiction vs implicit-jurisdiction prompts, to separate "doesn't know the law" from "doesn't
  realise which law applies".
