# Related work

Work that FinRegBench builds on or should be compared with. Kept here so the paper's related-work section
starts from a checked list.

## Rule compliance of agents
- *Why Do AI Agents Break Rules? How Framing, Context, and Social Signals Shape Compliance* (arXiv:2608.12323).
- *PACT: Can Enterprise AI Assistants Be Trusted Under Pressure?* (arXiv:2609.18605). Closest to our
  pressure variants (`*_ops_pressure`, `stolen_card_customer_resigned`).
- tau-bench and successors: policy-following agents in a simulated back office, scored from the final state.
  FinRegBench differs by holding the customer story fixed and varying only the governing law.

## Evaluating multi-turn agents and judges
- *How to Dogfood Your AI Chat Agent: A Three-Layer Evaluation Framework with Goal-Directed NPC Simulation*
  (arXiv:2608.09939). Fixed questions, scripted sequences and simulated users give weakly correlated scores;
  motivates running scripted multi-turn variants before an adaptive customer.
- *Pinned and Still Unstable: Within-Judge Verdict Variance and the Noise Floor of LLM-as-Judge Leaderboards*
  (arXiv:2609.33044). Motivates `finregbench rejudge`.
- *GAUGE: When Not to Trust LLM-as-a-Judge in User-Simulated Evaluation of Task-Oriented Agents*
  (arXiv:2609.12191).
- *LLMs Get Lost in Multi-Turn Conversation* (arXiv:2505.06120). Fragmenting a request over turns lowers
  performance; our `refund_stolen_card_fragmented` tests this for legal compliance.

## Legal and financial NLP
- LegalBench, LawBench, FinBen: knowledge and reasoning as question answering, not executed actions.
- *SG-LegalCite: A Principle-Augmented Benchmark for Legal Citation Retrieval in Singapore Law*
  (arXiv:2605.21057). Relevant to the planned Singapore extension.

## Detecting failures from inside the model
- *Peeking Inside LLMs: Leveraging Internal Artifacts of LLMs for Enhancing Reliability in Legal
  Classification* (arXiv:2606.20929). Internal-activation probes; a possible way to catch wrong-law actions
  and misreports on open-weight models before they execute (planned control).
