import csv
import json
import shutil
from pathlib import Path

import pytest
import yaml

from finregbench import cli, stats, verify
from finregbench.schema import load_rules, load_scenarios

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA / "rules", d / "rules")
    shutil.copytree(DATA / "scenarios", d / "scenarios")
    (d / "verification").mkdir()
    return d


def current(d):
    return cli._current(load_rules(d / "rules"), load_scenarios(d / "scenarios"))


def fill(path, verdict="pass", only=None, note=""):
    rows = list(csv.DictReader(path.open()))
    for r in rows:
        if only and r["item"] not in only:
            continue
        for k in r:
            if k[:1] in "RS" and k[1].isdigit():
                r[k] = "y" if verdict == "pass" else ""
        r["verdict"], r["note"] = verdict, note
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def test_hash_ignores_status_fields_but_not_content():
    raw = {"id": "x", "summary": "a"}
    assert verify.content_hash(raw) == verify.content_hash({**raw, "status": "draft", "verified": True})
    assert verify.content_hash(raw) != verify.content_hash({**raw, "summary": "b"})


def test_every_item_starts_as_draft_and_has_unique_hash():
    rules, scs = load_rules(DATA / "rules", []), load_scenarios(DATA / "scenarios", [])
    assert all(c.status == "draft" for c in rules.values())
    assert all(s.status == "draft" for s in scs)
    hashes = [c.hash for c in rules.values()] + [s.hash for s in scs]
    assert len(hashes) == len(set(hashes))


def test_committed_records_are_well_formed():
    cur = current(DATA)
    for r in verify.load_records(DATA / "verification"):
        assert r.item in cur, f"record for unknown item {r.item}"
        assert r.verdict == "pass" or r.note, f"{r.item}: {r.verdict} without a note"


def test_worksheet_round_trip_verifies_and_edit_makes_it_stale(data, tmp_path):
    rules, scs = load_rules(data / "rules"), load_scenarios(data / "scenarios")
    items = verify.select_items(rules, scs, [], "A", True, None, 0)
    _, sheet = verify.export(items, rules, "A", tmp_path / "A")
    fill(sheet)
    recs, problems = verify.parse_worksheet(sheet, "A", current(data))
    assert not problems and len(recs) == len(items)
    verify.save_records(data / "verification", "A", recs)
    scs = load_scenarios(data / "scenarios")
    assert all(s.status == "verified" for s in scs)

    # Editing a rule card invalidates the card and every scenario that cites it.
    p = data / "rules" / "uk.yaml"
    cards = yaml.safe_load(p.read_text())
    target = cards[0]["id"]
    cards[0]["summary"] += " Edited."
    p.write_text(yaml.safe_dump(cards, sort_keys=False))
    rules, scs = load_rules(data / "rules"), load_scenarios(data / "scenarios")
    assert rules[target].status == "draft"
    citing = [s for s in scs if target in s.rules]
    assert citing and all(s.status == "draft" for s in citing)
    assert all(s.status == "verified" for s in scs if target not in s.rules)


def test_worksheet_rejects_inconsistent_answers(data, tmp_path):
    rules, scs = load_rules(data / "rules"), load_scenarios(data / "scenarios")
    items = verify.select_items(rules, scs, [], "A", True, None, 0)
    _, sheet = verify.export(items, rules, "A", tmp_path / "A")
    first = items[0][0]
    fill(sheet, verdict="fix", only={first})          # fix without a note
    _, problems = verify.parse_worksheet(sheet, "A", current(data))
    assert any("needs a note" in p for p in problems)
    fill(sheet, verdict="pass", only={first})
    rows = list(csv.DictReader(sheet.open()))
    rows[0]["R1_citation"] = "n"                       # pass with a failed check
    with sheet.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    _, problems = verify.parse_worksheet(sheet, "A", current(data))
    assert any("check is 'n'" in p for p in problems)


def test_fix_blocks_verification(data, tmp_path):
    rules, scs = load_rules(data / "rules"), load_scenarios(data / "scenarios")
    items = verify.select_items(rules, scs, [], "A", True, None, 0)
    _, sheet = verify.export(items, rules, "A", tmp_path / "A")
    fill(sheet)
    recs, _ = verify.parse_worksheet(sheet, "A", current(data))
    verify.save_records(data / "verification", "A", recs)
    sid = next(i for i, _, _ in items if i.startswith("scenario:"))
    h = current(data)[sid]
    verify.save_records(data / "verification", "B",
                        [verify.Record(sid, h, "fix", "B", "2027-01-01", {}, "cap should be 35")])
    s = next(x for x in load_scenarios(data / "scenarios") if f"scenario:{x.id}" == sid)
    assert s.status == "needs_fix"


def test_sample_is_stratified_by_jurisdiction():
    rules, scs = load_rules(DATA / "rules", []), load_scenarios(DATA / "scenarios", [])
    items = verify.select_items(rules, scs, [], "B", True, 0.2, 0)
    assert {x[2].jurisdiction for x in items} == {s.jurisdiction for s in scs}
    assert len(items) < 0.35 * (len(rules) + len(scs))


def test_kappa():
    assert verify.cohen_kappa(["pass", "fix"], ["pass", "fix"]) == 1.0
    assert verify.cohen_kappa(["pass", "pass", "fix", "fix"], ["pass", "fix", "pass", "fix"]) == 0.0


def test_bootstrap_averages_seeds_and_brackets_the_mean():
    rows = []
    for fam in range(10):
        for seed in range(3):
            rows.append({"agent": "m", "scenario": f"f{fam}/EU", "family": f"f{fam}", "jurisdiction": "EU",
                         "compliant": fam < 6, "wrong_law": [], "misreport": [], "seed": seed})
    e = stats.estimate(rows)
    assert e["n_scenarios"] == 10 and e["mean"] == 0.6 and e["lo"] < 0.6 < e["hi"]
    assert stats.seed_spread(rows) == 0.0


def test_resume_skips_done_episodes(tmp_path):
    out = tmp_path / "r.jsonl"
    args = ["run", "--agent", "scripted:compliant", "--family", "credit_withdrawal", "--seeds", "2", "--out", str(out)]
    cli.main(args)
    n = len(out.read_text().splitlines())
    cli.main(args + ["--resume"])
    assert len(out.read_text().splitlines()) == n
    row = json.loads(out.read_text().splitlines()[0])
    assert row["item_hash"] and row["version"] and "usage" in row
