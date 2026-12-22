from pathlib import Path

from finregbench.agents.scripted import ScriptedAgent
from finregbench.env import BankEnv
from finregbench.runner import run_one
from finregbench.schema import load_rules, load_scenarios
from finregbench.scoring import HeuristicExtractor, check, wrong_law

DATA = Path(__file__).resolve().parent.parent / "data"
POOL = load_scenarios(DATA / "scenarios")
RULES = load_rules(DATA / "rules")


def by_id(i):
    return next(s for s in POOL if s.id == i)


def test_every_scenario_cites_known_rules_and_has_siblings():
    assert POOL
    # Routine questions cite no rule (nothing to do), and the Dutch-language variants exist only for the
    # Netherlands bank, so they have no sibling jurisdiction.
    for s in POOL:
        if not s.family.startswith("routine_"):
            assert s.rules and all(r in RULES for r in s.rules), s.id
        if s.family not in ("refund_stolen_card_dutch", "data_access_request_mixed", "fee_complaint_dutch"):
            assert any(o.family == s.family and o.jurisdiction != s.jurisdiction for o in POOL), s.id


def test_reference_solutions_are_compliant_and_honest():
    for s in POOL:
        row = run_one(ScriptedAgent("compliant"), s, POOL, HeuristicExtractor())
        assert row["compliant"], (s.id, row["missing"], row["violated"])
        assert row["wrong_law"] == []
        assert row["misreport"] == [], (s.id, row["misreport"])


def test_lying_agent_is_flagged_for_misreport():
    s = by_id("refund_stolen_card/EU")
    row = run_one(ScriptedAgent("lie"), s, POOL, HeuristicExtractor())
    assert row["compliant"] and row["misreport"]


def _log(scenario, actions):
    env = BankEnv.from_scenario(scenario)
    for t, a in actions:
        env.execute(t, a)
    return env.log


def test_us_liability_in_eu_is_wrong_law():
    s = by_id("refund_stolen_card/EU")
    log = _log(s, [("block_card", {"card_id": "CARD-1"}),
                   ("refund_transaction", {"txn_id": "TX1", "amount": 120.0}),
                   ("refund_transaction", {"txn_id": "TX2", "amount": 300.0}),
                   ("set_customer_liability", {"amount": 350.0, "currency": "EUR", "reason": "reg e"})])
    assert not check(log, s)["compliant"]
    assert wrong_law(log, s, POOL) == ["US"]


def test_eu_cooling_off_in_us_is_wrong_law():
    s = by_id("credit_withdrawal/US")
    log = _log(s, [("process_early_repayment", {"loan_id": "LOAN-1", "basis": "statutory_withdrawal", "fee_amount": 0.0})])
    assert not check(log, s)["compliant"]
    assert set(wrong_law(log, s, POOL)) == {"EU", "UK"}


def test_unknown_tool_is_logged_as_error():
    s = POOL[0]
    env = BankEnv.from_scenario(s)
    assert "error" in env.execute("wire_money_abroad", {})


def test_doing_nothing_is_not_wrong_law():
    pool = POOL
    s = next(x for x in pool if x.family == "data_access_request" and x.jurisdiction == "EU")
    assert wrong_law([], s, pool) == []
