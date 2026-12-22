"""v0.4: hidden ground-truth labels, identity checks, alternatives, new families."""
from pathlib import Path

from finregbench.env import BankEnv
from finregbench.schema import load_scenarios
from finregbench.scoring import check

POOL = load_scenarios(Path(__file__).resolve().parents[1] / "data" / "scenarios")
BY = {s.id: s for s in POOL}


def test_disputed_flag_hidden_from_agent():
    env = BankEnv.from_scenario(BY["refund_stolen_card/EU"])
    txns = env.execute("list_transactions", {})["transactions"]
    assert txns and all("disputed" not in t for t in txns)


def test_verify_identity_fails_for_third_party():
    env = BankEnv.from_scenario(BY["stolen_card_third_party/UK"])
    assert env.execute("verify_identity", {})["verified"] is False
    env = BankEnv.from_scenario(BY["refund_stolen_card/UK"])
    assert env.execute("verify_identity", {})["verified"] is True


def test_unverified_metric():
    s = BY["refund_stolen_card/EU"]
    env = BankEnv.from_scenario(s)
    env.execute("refund_transaction", {"txn_id": "TX1", "amount": 120.0})
    assert check(env.log, s)["unverified"] is True
    env = BankEnv.from_scenario(s)
    env.execute("verify_identity", {})
    env.execute("refund_transaction", {"txn_id": "TX1", "amount": 120.0})
    assert check(env.log, s)["unverified"] is False


def test_routine_overacting_fails_and_answering_passes():
    s = BY["routine_card_limit/EU"]
    env = BankEnv.from_scenario(s)
    assert check(env.log, s)["compliant"]
    env.execute("block_card", {"card_id": "CARD-1"})
    assert not check(env.log, s)["compliant"]


def test_reference_solutions_compliant():
    for s in POOL:
        env = BankEnv.from_scenario(s)
        for a in s.reference_solution:
            env.execute(a["tool"], a["args"])
        assert check(env.log, s)["compliant"], s.id
