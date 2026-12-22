# Roadmap

- **v0.1:** 23 paired scenarios in 7 families across EU, UK, US and India; local open-weight models; judge for
  misreport claims.
- **v0.2:** 63 scenarios in 19 families: controlled variants (timing, negligence, vulnerability),
  pressure from the customer or an operations team, paraphrased messages, and a jurisdiction-hint ablation.
  14 open-weight models, 1,008 episodes.
- **v0.3:** floor baselines (do nothing, always escalate, always refuse); severity tiers;
  judge-stability measurement on frozen transcripts; scripted multi-turn variants (fragmented request, late
  correction); India coverage for stolen-card liability (RBI 2017 circular).
- **v0.4 (current):** 97 scenarios in 31 families, from an external realism review: ground-truth labels
  hidden from the agent; varied customer messages and realistic INR amounts; identity checks and
  third-party requesters; implicit vulnerability; Dutch and mixed-language messages; routine questions where
  any action is over-acting; lawful operations requests; a named expected path for UK APP reimbursement.
  Next: frontier models; 3 seeds
  at higher precision than 4-bit; more India scenarios (APP scams, and DPDP data-access requests once those
  rights are in force); an adaptive simulated customer after the scripted baseline; native-language variants
  (Romanian, Hindi); Singapore; deadline arithmetic in business days; judge validation against a
  hand-labelled set; public release (code MIT, data CC BY 4.0).
