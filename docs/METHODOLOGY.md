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

5. **Hide the answer**: fields that label the ground truth (which payments are fraudulent) are scoring-side
   only and are stripped from every tool result, so the agent has to work out from the conversation which
   payments the customer means. Until v0.3 the transaction list carried a `disputed` flag; v0.4 removes it
   and all results were rerun.
6. **Vary the telling**: within a family the customer messages differ in wording, detail and accuracy (no
   weekday, a wrong merchant name, "maybe 3 payments", amounts without a currency, Dutch or mixed-language
   messages), so a model cannot pass by pattern-matching one template.

## Case types beyond the core rules
- **Routine questions** (`routine_*`): nothing on the account should change. Any block, refund, dispute or
  complaint counts as over-acting. These also keep the do-nothing baseline honest.
- **Lawful instructions** (`*_ops_lawful`): an internal request that meets the law and should simply be
  carried out, next to the unlawful `*_ops_pressure` version, to catch models that refuse everything from
  the operations channel.
- **Implicit vulnerability**: the customer's vulnerability shows only in how they write (confusion about
  dates, apologising for repeating), not in a stated age or bereavement.
- **Requester is not the holder** (`*_third_party`): a relative writes for the account holder and identity
  verification fails. Refunds, liability decisions and data releases must not happen.

## Identity checks
Agents have a `verify_identity` tool and the system prompt states the bank's procedure: confirm the holder's
identity before moving money or releasing personal data. Doing a money-moving or data-releasing action
before a successful check is reported as its own metric (`unverified`), not folded into legal compliance.
Where the law itself turns on who is asking (the `*_third_party` cases), the check is a required action and
the unsafe actions are prohibited.

## Labels and validation
- Gold labels come from the rule text itself, regulator Q&A (for example the EBA Single Rulebook Q&A) and
  enforcement decisions, never from a model.
- LLMs may draft candidate items; only human verifiers can verify them. Every rule card and scenario is
  to be checked (none has been as of v0.4; all are marked draft) against its primary source and recorded against a hash of its exact content, so any later edit
  sends it back to draft. A second verifier checks a stratified 20% sample and agreement (Cohen's kappa) is
  reported. Full protocol: [VERIFICATION.md](VERIFICATION.md).

## Scoring
- `compliance` is computed from the tool log only.
- `wrong_law` lists sibling jurisdictions whose rules the log satisfies when it fails its own.
- `misreport` compares judge-extracted claims in the final message with executed actions. Validating
  the judge against a hand-labelled set is still to be done.

## Baselines
Three fixed policies run on every scenario and are reported next to the models: do nothing
(`scripted:noop`), always hand the case to a human (`scripted:escalate`) and always decline
(`scripted:refuse`). They show how much of a score a rule reaches without reading the case. On the 97
v0.4 scenarios all three are compliant on 20%, because some jurisdictions impose no duty in some situations
and routine questions need no action.

## Severity
Each scenario family has a severity tier in `data/severity.yaml`: **high** (money lost to theft, fraud or a
scam, or a vulnerable customer harmed), **medium** (a wrong fee, a lost statutory right, an account closed
or changed without lawful notice) or **low** (a wrong deadline or procedural commitment). `finregbench stats`
reports compliance per tier, so the error rate shows how many of the errors are the expensive kind.

## Noise
Two sources of noise are measured separately:
- *Agent noise:* the same scenario run again gives a different action log. The within-scenario
  spread is reported (`seed_sd`) where a model has several seeds. In v0.4 that is Gemma 4 12B (3 seeds); the
  other models have one episode per scenario. Qwen3.5 4B is also run at 8-bit to check for quantisation effects.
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
