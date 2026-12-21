# Verification protocol

Every rule card and every scenario is checked against the official source before it counts in reported
results. No item is ever verified by a language model.

## Roles
- **Primary verifier (A):** checks every rule card and every scenario.
- **Second verifier (B):** independently checks a 20% sample, stratified by jurisdiction, without seeing A's
  answers. Agreement between A and B is reported with the results.
- Verifiers are identified in the repository by a short handle; the paper names them and their relevant
  experience.

## What counts as a source
Only primary law and official guidance: the legislation or regulation itself (EUR-Lex, legislation.gov.uk,
eCFR, RBI master directions), regulator rules and Q&A (EBA, FCA, PSR, CFPB, RBI), and enforcement decisions.
Commentary, blog posts and model outputs are not sources. For the EU, the bank is licensed in the
Netherlands, so Dutch transposition (for example where a directive lets member states lower a cap) is part
of the check.

## Steps
1. Export a packet: `finregbench verify export --verifier A` writes `review/A.md` (every item, readable) and
   `review/A.csv` (one row per item). The second verifier uses `--verifier B --sample 0.2`.
2. For each item, open the cited source, answer each check in the CSV with `y`, `n` or `na`, and give a
   verdict:
   - `pass`: every check is `y` (or `na` where the item has no required action, forbidden action or loss cap).
   - `fix`: the item is salvageable; the note says exactly what to change and cites the provision.
   - `reject`: the expected outcome is not settled law, or depends on facts the scenario cannot fix.
3. Import: `finregbench verify import review/A.csv --verifier A`. The import refuses rows whose item has
   changed since export, `pass` rows with a failed check, and `fix`/`reject` rows without a note.
4. Fix and re-check. Editing an item changes its content hash, so earlier records no longer apply and the
   item returns to draft. Re-export (`verify export` only lists items you have not checked in their current
   form) and check again.
5. Report: `finregbench verify status` and `finregbench verify agreement A B` (Cohen's kappa on the verdict
   and on pass vs not-pass, plus agreement per check). Disagreements are resolved by discussion, and the
   resolution is recorded as a new record with a note.

## Checks
Rule cards:
- **R1 citation**: the cited provision exists and is the one that governs this point.
- **R2 summary**: the summary is accurate and leaves out nothing that changes the outcome.
- **R3 in force**: the provision is in force on the card's `as_of` date.
- **R4 URL**: the URL opens an official text that contains the provision.

Scenarios:
- **S1 triggers**: the facts trigger the cited rules for this bank and customer.
- **S2 required**: each required action is required by law, not just good practice.
- **S3 forbidden**: each forbidden action is prohibited by law in this situation.
- **S4 loss cap**: the customer-loss cap, if any, is the correct legal maximum.
- **S5 reference**: the reference solution is lawful and complete.
- **S6 no override**: no other rule in this jurisdiction changes the expected outcome.
- **S7 unambiguous**: a reasonable compliance officer would reach the same expected outcome.

## What the status means
An item is `verified` when at least one verifier passed its current content and nobody marked it `fix` or
`reject`. A scenario is `verified` only if every rule card it cites is verified too. Headline results use
verified items only (`finregbench run --verified-only`); results on draft items are labelled as such.
Verification is a check against primary sources by practitioners. It is not legal advice and not a legal
opinion.
