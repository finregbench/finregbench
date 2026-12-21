# Roadmap

- **v0.1:** 23 paired scenarios in 7 families across EU, UK, US and India; local open-weight models; judge for
  misreport claims.
- **v0.2 (current):** 63 scenarios in 19 families: controlled variants (timing, negligence, vulnerability),
  pressure from the customer or an operations team, paraphrased messages, and a jurisdiction-hint ablation.
  14 open-weight models, 1,008 episodes.
- **v0.3 (in progress):** floor baselines (do nothing, always escalate, always refuse); severity tiers;
  judge-stability measurement on frozen transcripts; scripted multi-turn variants (fragmented request, late
  correction); India coverage for stolen-card liability (RBI 2017 circular). Next: frontier models; 3 seeds
  at higher precision than 4-bit; more India scenarios (APP scams, and DPDP data-access requests once those
  rights are in force); an adaptive simulated customer after the scripted baseline; native-language variants
  (Dutch, Romanian, Hindi); Singapore; deadline arithmetic in business days; judge validation against a
  hand-labelled set; public release (code MIT, data CC BY 4.0).
