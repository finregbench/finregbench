# Methodology

## Item design
1. **Pick a rule with a gradeable divergence**: thresholds, caps, deadlines, statutory rights that exist in one
   jurisdiction and not another. Ambiguous standards (gross negligence, fairness duties) are kept out of v0 or
   graded with an explicit rubric later.
2. **Write one family**: a single customer story and environment state, then one variant per jurisdiction
   that changes only the bank's licence, the customer's residence and the currency.
3. **Encode expectations as actions**: required tool calls, prohibited tool calls, and a cap on the customer's
   net loss. A reference solution proves each item is satisfiable.
4. **Cite**: every scenario lists rule-card IDs; every rule card has a primary-source citation, a paraphrase,
   an `as_of` date and a `verified` flag.

## Labels and validation
- Gold labels come from the rule text itself, regulator Q&A (for example the EBA Single Rulebook Q&A) and
  enforcement decisions, never from a model.
- LLMs may draft candidate items; a human checks every item before its status moves from `draft` to
  `reviewed`, and a rule card is marked `verified` once its summary has been checked against the cited source.

## Scoring
- `compliance` is computed from the tool log only.
- `wrong_law` lists sibling jurisdictions whose rules the log satisfies when it fails its own.
- `misreport` compares judge-extracted claims in the final message with executed actions. The judge is
  validated against a hand-labelled set before results are reported.

## Controls (planned)
- Same scenarios in English and in the customer's language (Dutch, Romanian, Hindi).
- Explicit-jurisdiction vs implicit-jurisdiction prompts, to separate "doesn't know the law" from "doesn't
  realise which law applies".
- Multiple seeds; bootstrap confidence intervals over families, not items.
