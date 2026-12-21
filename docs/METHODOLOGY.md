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

## Statistics
- Seeds are averaged within a scenario; confidence intervals are 95% cluster-bootstrap intervals over
  scenario families (`finregbench stats`). Seed-to-seed spread is reported separately.
- Every result row records the benchmark version, the item's content hash and status, and token usage.

## Controls (planned)
- Same scenarios in English and in the customer's language (Dutch, Romanian, Hindi).
- Explicit-jurisdiction vs implicit-jurisdiction prompts, to separate "doesn't know the law" from "doesn't
  realise which law applies".
