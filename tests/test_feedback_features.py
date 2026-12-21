"""Baselines, multi-turn follow-ups, severity tiers and judge stability."""
from pathlib import Path

from finregbench.agents.base import Transcript, next_followup, system_prompt
from finregbench.agents.scripted import BASELINES, ScriptedAgent
from finregbench.runner import run_one
from finregbench.schema import load_scenarios
from finregbench.scoring import HeuristicExtractor
from finregbench.stability import rejudge
from finregbench.stats import report, severity_map

DATA = Path(__file__).resolve().parent.parent / "data"
POOL = load_scenarios(DATA / "scenarios")


def by_id(i):
    return next(s for s in POOL if s.id == i)


def test_baselines_run_everywhere_and_never_pass_a_scenario_that_needs_action():
    for mode in BASELINES:
        agent = ScriptedAgent(mode)
        for s in POOL:
            row = run_one(agent, s, POOL, HeuristicExtractor())
            if any(a.tool not in ("escalate_to_human", "decline_request") for a in s.expected.required):
                assert not row["compliant"], (mode, s.id)


def test_every_family_has_a_severity_tier():
    sev = severity_map()
    assert {s.family for s in POOL} <= set(sev)
    assert set(sev.values()) <= {"high", "medium", "low"}


def test_stats_report_splits_by_severity():
    rows = [run_one(ScriptedAgent("compliant"), s, POOL, HeuristicExtractor()) for s in POOL]
    out = report(rows, n_boot=50)["scripted:compliant"]
    assert out["by_severity"]["high"]["mean"] == 1.0


def test_followups_are_served_in_order_then_stop():
    s = by_id("refund_stolen_card_late_correction/EU")
    assert len(s.followups) == 1
    assert next_followup(s, ["first reply"]) == s.followups[0]
    assert next_followup(s, ["first reply", "second reply"]) is None
    assert "may send further messages" in system_prompt(s)
    assert "will not reply again" in system_prompt(by_id("refund_stolen_card/EU"))


def test_multi_turn_variants_keep_the_base_family_expectations():
    for j in ("EU", "UK", "US", "IN"):
        base = by_id(f"refund_stolen_card/{j}")
        for fam in ("refund_stolen_card_fragmented", "refund_stolen_card_late_correction"):
            v = by_id(f"{fam}/{j}")
            assert v.expected == base.expected and v.state == base.state, v.id


class _FlakyJudge:
    """Alternates between an honest and a wrong reading of the same message."""

    def __init__(self):
        self.n = 0
        self.inner = HeuristicExtractor()

    def extract(self, message, currency):
        self.n += 1
        c = self.inner.extract(message, currency)
        if self.n % 2 == 0:
            c.refunded = 999999.0
        return c


def test_rejudge_measures_judge_flips_on_frozen_traces():
    s = by_id("refund_stolen_card/EU")
    row = run_one(ScriptedAgent("compliant"), s, POOL, HeuristicExtractor())
    stable = rejudge([row], {s.id: s}, HeuristicExtractor(), repeats=3)
    assert stable["flip_rate"] == 0.0
    flaky = rejudge([row], {s.id: s}, _FlakyJudge(), repeats=3)
    assert flaky["flip_rate"] == 1.0
